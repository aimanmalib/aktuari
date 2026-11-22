"""CoinMarketCap client against a scripted local server: pacing, retries, receipts, and the key never leaking."""

import gzip
import io
import logging
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aktuari import cmc
from aktuari.store import Store
from tests.cmc_fake import FAKE_KEY, FakeClock, FakeCMC, envelope, fake_config

OK = (200, envelope([{"id": 1, "symbol": "BTC"}], credit_count=1), {})
LIMITED = (429, envelope(None, credit_count=0, error_code=1008, error_message="minute limit"), {"Retry-After": "7"})
ANON_LIMIT = (429, envelope(None, credit_count=0, error_code=1022, error_message="anonymous limit"), {})
DOWN = (503, envelope(None, credit_count=0, error_code=500, error_message="unavailable"), {})


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.store = Store(root / "aktuari.sqlite", root / "mentah")
        self.addCleanup(self.store.close)
        self.clock = FakeClock()
        self.logs = io.StringIO()
        handler = logging.StreamHandler(self.logs)
        handler.setLevel(logging.DEBUG)
        logger = logging.getLogger("aktuari")
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        self.addCleanup(logger.removeHandler, handler)

    def client(self, fake, key):
        return cmc.Client(fake_config(fake.url), key, store=self.store, sleep=self.clock.sleep, clock=self.clock.clock)

    def test_keyed_call_sends_key_in_header_only_and_writes_receipt(self):
        with FakeCMC([OK]) as fake:
            reply = self.client(fake, FAKE_KEY).get("/v1/cryptocurrency/map", {"listing_status": "inactive"})
        self.assertEqual(reply.json()["data"][0]["symbol"], "BTC")
        sent = fake.requests[0]
        self.assertEqual(sent["path"], "/v1/cryptocurrency/map?listing_status=inactive")
        self.assertEqual(sent["headers"].get("x-cmc_pro_api_key"), FAKE_KEY)
        (receipt,) = self.store.receipts()
        self.assertEqual(receipt.endpoint, "/v1/cryptocurrency/map")
        self.assertEqual(receipt.params, {"listing_status": "inactive"})
        self.assertEqual((receipt.http_status, receipt.credit_count, receipt.mode), (200, 1, "keyed"))
        self.assertRegex(receipt.fetched_at, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z$")
        self.assertEqual(self.store.read_raw(receipt), reply.body)

    def test_keyless_uses_public_api_prefix_and_no_key_header(self):
        with FakeCMC([OK]) as fake:
            client = self.client(fake, None)
            client.get("/v2/cryptocurrency/info", {"symbol": "PEPE"})
        self.assertEqual(client.mode, "keyless")
        self.assertTrue(fake.requests[0]["path"].startswith("/public-api/v2/cryptocurrency/info?"))
        self.assertNotIn("x-cmc_pro_api_key", fake.requests[0]["headers"])

    def test_keyless_pacing_is_one_call_per_configured_interval(self):
        with FakeCMC([OK]) as fake:
            client = self.client(fake, None)
            for _ in range(3):
                client.get("/v1/cryptocurrency/map")
        interval = fake_config(fake.url)["api"]["keyless_min_interval_seconds"]
        self.assertEqual(self.clock.sleeps, [interval, interval])

    def test_keyless_call_cap_stops_before_sending(self):
        with FakeCMC([OK]) as fake:
            client = self.client(fake, None)
            cap = fake_config(fake.url)["api"]["keyless_max_calls_per_run"]
            for _ in range(cap):
                client.get("/v1/cryptocurrency/map")
            with self.assertRaises(cmc.CMCError) as caught:
                client.get("/v1/cryptocurrency/map")
        self.assertIsNone(caught.exception.receipt)
        self.assertEqual(len(fake.requests), cap)

    def test_429_is_retried_with_backoff_and_retry_after(self):
        with FakeCMC([LIMITED, DOWN, OK]) as fake:
            reply = self.client(fake, FAKE_KEY).get("/v1/key/info")
        self.assertEqual(reply.receipt.attempt, 3)
        statuses = [(r.http_status, r.attempt) for r in self.store.receipts()]
        self.assertEqual(statuses, [(429, 1), (503, 2), (200, 3)])
        retry = fake_config(fake.url)["api"]["retry"]
        # First wait honours Retry-After (7 s > backoff); second is backoff * factor. Pacing adds nothing after a wait.
        self.assertEqual(self.clock.sleeps, [7.0, retry["backoff_seconds"] * retry["backoff_factor"]])

    def test_gives_up_after_max_attempts_with_last_receipt(self):
        with FakeCMC([DOWN]) as fake, self.assertRaises(cmc.CMCError) as caught:
            self.client(fake, FAKE_KEY).get("/v1/key/info")
        attempts = fake_config(fake.url)["api"]["retry"]["max_attempts"]
        self.assertEqual(len(fake.requests), attempts)
        self.assertEqual(caught.exception.receipt.attempt, attempts)
        self.assertEqual(len(self.store.receipts()), attempts)

    def test_stop_error_code_is_not_retried(self):
        with FakeCMC([ANON_LIMIT, OK]) as fake, self.assertRaises(cmc.CMCError) as caught:
            self.client(fake, None).get("/v1/cryptocurrency/map")
        self.assertEqual(len(fake.requests), 1)
        self.assertIn("1022", str(caught.exception))

    def test_network_error_is_retried_and_recorded(self):
        with FakeCMC([OK]) as fake:
            pass  # server closed: every call fails to connect
        cfg = fake_config(fake.url)
        cfg["api"]["retry"]["max_attempts"] = 2
        client = cmc.Client(cfg, FAKE_KEY, store=self.store, sleep=self.clock.sleep, clock=self.clock.clock)
        with self.assertRaises(cmc.CMCError):
            client.get("/v1/key/info")
        self.assertEqual([r.http_status for r in self.store.receipts()], [0, 0])

    def test_from_env_reads_key_only_from_configured_variable(self):
        cfg = fake_config("http://127.0.0.1:9")
        with mock.patch.dict(os.environ, {"CMC_API_KEY": f"  {FAKE_KEY}\n"}):
            self.assertEqual(cmc.Client.from_env(cfg).mode, "keyed")
        with mock.patch.dict(os.environ, {"CMC_API_KEY": ""}):
            self.assertEqual(cmc.Client.from_env(cfg).mode, "keyless")

    def test_key_never_appears_in_receipts_logs_raw_files_or_errors(self):
        echo = (500, envelope(None, error_code=500, error_message=f"bad key {FAKE_KEY}"), {})
        with FakeCMC([LIMITED, echo, OK]) as fake:
            client = self.client(fake, FAKE_KEY)
            client.get("/v1/cryptocurrency/info", {"id": "1,2", "CMC_PRO_API_KEY": FAKE_KEY, "note": FAKE_KEY})
        with FakeCMC([echo]) as fake:
            cfg = fake_config(fake.url)
            cfg["api"]["retry"]["max_attempts"] = 1
            client = cmc.Client(cfg, FAKE_KEY, store=self.store, sleep=self.clock.sleep, clock=self.clock.clock)
            with self.assertRaises(cmc.CMCError) as caught:
                client.get("/v1/key/info")
        self.assertNotIn(FAKE_KEY, str(caught.exception))
        self.assertNotIn(FAKE_KEY, self.logs.getvalue())
        self.assertIn("/v1/cryptocurrency/info", self.logs.getvalue())
        for receipt in self.store.receipts():
            self.assertNotIn(FAKE_KEY, repr(receipt))
        db_text = "\n".join(map(repr, sqlite3.connect(self.store.database).execute("SELECT * FROM receipts")))
        self.assertNotIn(FAKE_KEY, db_text)
        self.assertNotIn("CMC_PRO_API_KEY", db_text)
        for path in self.store.raw_dir.rglob("*.json.gz"):
            self.assertNotIn(FAKE_KEY, gzip.decompress(path.read_bytes()).decode())
        echoed = [r for r in self.store.receipts() if r.http_status == 500]
        self.assertTrue(echoed)
        self.assertIn(b"bad key [redacted]", self.store.read_raw(echoed[0]))


if __name__ == "__main__":
    unittest.main()
