"""Addresses with no file: an asset id without a static page is sent to the client page, anything else gets the site's
own not-found page with status 404 (not the stock "Error response" page), in the address's language."""

from __future__ import annotations

import http.client
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path

from aktuari import catalogue, config
from aktuari.server import make_server
from aktuari.site import build
from tests.test_server import StubProof
from tests.test_site import small_catalogue

STOCK_ERROR = b"Error response"


class NotFoundTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.model = build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model"))
        cls.catalogue = small_catalogue(cls.cfg)
        cls.assets = catalogue.Assets(cls.catalogue, cls.cfg)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out, assets_document=cls.catalogue)
        cls.proof = StubProof()
        cls.server = make_server(cls.cfg, cls.out, cls.proof, "127.0.0.1", 0)
        threading.Thread(target=cls.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def ask(self, path: str, method: str = "GET"):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        self.addCleanup(conn.close)
        conn.request(method, path)
        reply = conn.getresponse()
        return reply.status, reply, reply.read()

    def unpaged_id(self) -> int:
        return next(row["id"] for row in self.assets.rows if not self.assets.has_page(row))

    def paged_id(self) -> int:
        return next(row["id"] for row in self.assets.rows if self.assets.has_page(row))

    def test_the_not_found_page_is_built_in_every_language_and_kept_out_of_search_engines(self):
        date = self.model["snapshot_at"][:10]
        for prefix, home in (("", "/ms/"), ("ms/", "/")):
            text = (self.out / prefix / "404" / "index.html").read_text(encoding="utf-8")
            self.assertIn('<meta name="robots" content="noindex">', text)
            self.assertIn('<form class="finder" role="search"', text)
            self.assertIn(date, text)
            # No language redirect and no alternates: the twin page is a real file and would answer 200.
            self.assertNotIn("location.replace(", text)
            self.assertNotIn('rel="alternate"', text)
            self.assertRegex(text, rf'<a class="lang" href="{home}"')
        other = (self.out / "kaedah" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("noindex", other)

    def test_an_asset_id_without_a_static_page_redirects_to_the_client_page(self):
        asset_id = self.unpaged_id()
        for method in ("GET", "HEAD"):
            for path, target in (
                (f"/aset/{asset_id}/", f"/aset/?id={asset_id}"),
                (f"/aset/{asset_id}", f"/aset/?id={asset_id}"),
                (f"/ms/aset/00{asset_id}/", f"/ms/aset/?id={asset_id}"),
            ):
                status, reply, body = self.ask(path, method)
                self.assertEqual(status, 302, f"{method} {path}")
                self.assertEqual(reply.getheader("Location"), target)
                self.assertEqual(body, b"")

    def test_an_asset_with_a_static_page_is_served_not_redirected(self):
        status, _, body = self.ask(f"/aset/{self.paged_id()}/")
        self.assertEqual(status, 200)
        self.assertIn(b'<span class="sym">', body)

    def test_a_missing_address_gets_the_site_page_with_status_404(self):
        for path, lang in (("/tiada-q4/", "en"), ("/aset/abc/", "en"), ("/ms/tiada/", "ms"), ("/static/x.css", "en")):
            status, reply, body = self.ask(path)
            self.assertEqual(status, 404, path)
            self.assertNotIn(STOCK_ERROR, body, path)
            self.assertIn(b"<form", body, path)
            self.assertIn(f'<html lang="{lang}">'.encode(), body, path)
            self.assertEqual(reply.getheader("Content-Type"), "text/html; charset=utf-8")
            self.assertEqual(reply.getheader("Cache-Control"), config.get(self.cfg, "server.error_cache_control"))
        status, _, body = self.ask("/tiada/", "HEAD")
        self.assertEqual((status, body), (404, b""))

    def test_the_proof_route_is_unchanged(self):
        status, reply, body = self.ask("/api/bukti/abc")
        self.assertEqual(status, 404)
        self.assertEqual(json.loads(body)["reason"], "bad_id")
        self.assertEqual(reply.getheader("Content-Type"), "application/json; charset=utf-8")

    def test_the_client_page_names_the_snapshot_date_and_offers_search_for_an_unknown_id(self):
        date = self.model["snapshot_at"][:10]
        for prefix in ("", "ms/"):
            text = (self.out / prefix / "aset" / "index.html").read_text(encoding="utf-8")
            data = json.loads(re.search(r'class="client-data">(.*?)</script>', text, re.S).group(1))
            self.assertEqual(data["date"], date)
            self.assertIn("{date}", data["text"]["missing"])
            self.assertRegex(text, r'<div data-isi="miss" hidden><form class="finder"')
        script = (self.out / "static" / "asset-client.js").read_text(encoding="utf-8")
        self.assertIn('slot("miss").hidden = false', script)
        self.assertIn("date: data.date", script)


if __name__ == "__main__":
    unittest.main()
