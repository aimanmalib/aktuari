"""`aktuari layan`: static files with no-transform headers, the proof route, and which visitor address is trusted."""

import http.client
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from aktuari import config
from aktuari.clientip import ClientAddress
from aktuari.server import make_server
from tests.test_cli import run


class StubProof:
    def __init__(self, status=200, document=None):
        self.status = status
        self.document = document or {"source": "live"}
        self.calls: list[tuple[str, str]] = []

    def lookup(self, asset_id, bucket):
        self.calls.append((asset_id, bucket))
        return self.status, self.document


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)
        (self.site / "index.html").write_text("<!doctype html><title>home</title>", encoding="utf-8")
        (self.site / "base.css").write_text("body{}", encoding="utf-8")
        (self.site / "empty").mkdir()
        (self.site / "cari").mkdir()
        (self.site / "cari" / "index.html").write_text("<!doctype html><title>search</title>", encoding="utf-8")
        self.proof = StubProof()
        self.start()

    def start(self):
        self.server = make_server(self.cfg, self.site, self.proof, "127.0.0.1", 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def get(self, path: str, headers: dict | None = None):
        request = urllib.request.Request(self.base + path, headers=headers or {})  # noqa: S310 (local test server)
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:  # noqa: S310 (local test server)
                return reply.status, reply.headers, reply.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, exc.read()

    def test_html_and_assets_carry_no_transform(self):
        status, headers, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"home", body)
        self.assertEqual(headers["Cache-Control"], config.get(self.cfg, "server.html_cache_control"))
        self.assertIn("no-transform", headers["Cache-Control"])
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(headers["Content-Type"], "text/html; charset=utf-8")
        status, headers, _ = self.get("/base.css?v=abc")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], config.get(self.cfg, "server.asset_cache_control"))
        self.assertIn("no-transform", headers["Cache-Control"])

    def test_missing_files_are_not_cached(self):
        # A cached 404 outlives the fix: a favicon added later stayed 404 at the CDN for hours.
        for path in ("/favicon.ico", "/missing/", "/empty/"):
            status, headers, _ = self.get(path)
            self.assertEqual(status, 404, path)
            self.assertEqual(headers["Cache-Control"], config.get(self.cfg, "server.error_cache_control"), path)
        status, headers, _ = self.get("/base.css")
        self.assertEqual(headers["Cache-Control"], config.get(self.cfg, "server.asset_cache_control"))

    def test_page_without_trailing_slash_is_served_not_redirected(self):
        port = self.server.server_address[1]
        for method in ("GET", "HEAD"):
            for path in ("/cari", "/cari?q=x", "/cari/"):
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                self.addCleanup(conn.close)
                conn.request(method, path)
                reply = conn.getresponse()
                body = reply.read()
                self.assertEqual(reply.status, 200, f"{method} {path}")
                self.assertIn("no-transform", reply.getheader("Cache-Control"))
                if method == "GET":
                    self.assertIn(b"search", body)

    def test_no_directory_listing_and_no_escape(self):
        self.assertEqual(self.get("/empty/")[0], 404)
        self.assertEqual(self.get("/../../etc/passwd")[0], 404)

    def test_proof_route(self):
        self.proof.document = {"id": "1", "source": "live"}
        status, headers, body = self.get("/api/bukti/0001")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"id": "1", "source": "live"})
        self.assertTrue(headers["Content-Type"].startswith("application/json"))
        self.assertEqual(headers["Cache-Control"], config.get(self.cfg, "server.api_cache_control"))
        self.assertEqual(self.proof.calls, [("1", "127.0.0.1")])

    def test_bad_ids_never_reach_the_api(self):
        too_long = "9" * (config.get(self.cfg, "proof.max_id_digits") + 1)
        for path in ("/api/bukti/", "/api/bukti/abc", "/api/bukti/1;2", f"/api/bukti/{too_long}", "/api/bukti/-1"):
            status, _, body = self.get(path)
            self.assertEqual(status, 404, path)
            self.assertEqual(json.loads(body)["reason"], "bad_id")
        self.assertEqual(self.proof.calls, [])

    def test_refusal_sends_retry_after(self):
        self.proof.status, self.proof.document = 429, {"reason": "rate_limit_ip", "retry_after_seconds": 42}
        status, headers, _ = self.get("/api/bukti/5")
        self.assertEqual((status, headers["Retry-After"]), (429, "42"))

    def test_bucket_uses_cloudflare_header_only_through_a_cloudflare_hop(self):
        self.get("/api/bukti/1", {"X-Real-Ip": "198.51.100.7", "CF-Connecting-IP": "192.0.2.1"})
        self.get("/api/bukti/1", {"X-Real-Ip": "162.158.1.1", "CF-Connecting-IP": "192.0.2.1"})
        self.assertEqual([bucket for _, bucket in self.proof.calls], ["198.51.100.7", "192.0.2.1"])


class ClientAddressTest(unittest.TestCase):
    def setUp(self):
        self.addr = ClientAddress(config.load())

    def test_direct_visitor_cannot_forge_headers(self):
        self.assertEqual(self.addr.bucket("198.51.100.7", "162.158.1.1", "192.0.2.1"), "198.51.100.7")

    def test_proxy_then_cloudflare_trusts_connecting_ip(self):
        self.assertEqual(self.addr.bucket("10.0.1.4", "162.158.1.1", "192.0.2.1"), "192.0.2.1")

    def test_proxy_then_non_cloudflare_hop_ignores_connecting_ip(self):
        self.assertEqual(self.addr.bucket("10.0.1.4", "198.51.100.7", "192.0.2.1"), "198.51.100.7")

    def test_proxy_without_real_ip_is_the_peer(self):
        self.assertEqual(self.addr.bucket("10.0.1.4", None, "192.0.2.1"), "10.0.1.4")

    def test_ipv6_is_bucketed_by_64(self):
        a = self.addr.bucket("10.0.1.4", "2606:4700::1", "2001:db8:1:2:aaaa::1")
        b = self.addr.bucket("10.0.1.4", "2606:4700::1", "2001:db8:1:2:bbbb::9")
        self.assertEqual(a, b)
        self.assertEqual(a, "2001:db8:1:2::/64")
        self.assertEqual(self.addr.bucket("::ffff:198.51.100.7", None, None), "198.51.100.7")

    def test_bad_values(self):
        self.assertEqual(self.addr.bucket("not-an-ip", None, None), "unknown")
        self.assertEqual(self.addr.bucket("10.0.1.4", "162.158.1.1", "garbage"), "162.158.1.1")


class LayanCliTest(unittest.TestCase):
    def test_refuses_a_folder_without_a_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run("layan", "--site", tmp, "--port", "0")
        self.assertEqual(code, 1)
        self.assertIn("no index.html", err)


if __name__ == "__main__":
    unittest.main()
