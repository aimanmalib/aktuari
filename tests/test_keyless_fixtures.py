"""The keyless fixture tool (against a local fake) and the integrity of the committed keyless fixtures."""

import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from aktuari import config, receipts
from tests.cmc_fake import FakeClock, FakeCMC, envelope, fake_config
from tools import keyless_fixtures

ROOT = Path(__file__).resolve().parent.parent


class FixtureToolTest(unittest.TestCase):
    def test_fetch_writes_bodies_receipts_and_source_without_a_key(self):
        clock = FakeClock()
        asset = {"id": 1, "symbol": "X", "quote": {"USD": 1}, "platform": {"id": 2, "token_address": "0xabc"}}
        with FakeCMC([(200, envelope([asset]), {})]) as fake, tempfile.TemporaryDirectory() as tmp:
            cfg = fake_config(fake.url)
            out = Path(tmp)
            with contextlib.redirect_stdout(io.StringIO()):
                code = keyless_fixtures.fetch(cfg, out, sleep=clock.sleep, clock=clock.clock)
            self.assertEqual(code, 0)
            calls = config.get(cfg, "fixtures.keyless")
            self.assertEqual(len(fake.requests), len(calls))
            for sent in fake.requests:
                self.assertTrue(sent["path"].startswith("/public-api/"))
                self.assertNotIn("x-cmc_pro_api_key", sent["headers"])
            self.assertIn("aux=", fake.requests[0]["path"])
            records = json.loads((out / "receipts.json").read_text())
            self.assertEqual([r["name"] for r in records], [c["name"] for c in calls])
            for rec in records:
                self.assertNotIn("raw_path", rec)
                fixture = (out / rec["file"]).read_bytes()
                self.assertEqual(hashlib.sha256(fixture).hexdigest(), rec["fixture_sha256"])
                self.assertNotEqual(rec["fixture_sha256"], rec["sha256"])
                self.assertEqual(json.loads(fixture)["data"], [{"id": 1, "symbol": "X", "platform": {"id": 2}}])
            self.assertIn("| map_active.json |", (out / "SOURCE.md").read_text())
            interval = config.get(cfg, "api.keyless_min_interval_seconds")
            self.assertEqual(clock.sleeps, [interval] * (len(calls) - 1))

    def test_only_fetches_named_fixtures_and_keeps_earlier_receipts(self):
        clock = FakeClock()
        refused = (429, envelope(None, credit_count=0, error_code=1022, error_message="anonymous limit"), {})
        with FakeCMC([refused, (200, envelope([{"id": 2}]), {})]) as fake, tempfile.TemporaryDirectory() as tmp:
            cfg = fake_config(fake.url)
            out = Path(tmp)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                first = keyless_fixtures.fetch(cfg, out, {"info_pepe"}, sleep=clock.sleep, clock=clock.clock)
                second = keyless_fixtures.fetch(cfg, out, {"info_pepe"}, sleep=clock.sleep, clock=clock.clock)
            self.assertEqual((first, second), (1, 0))
            records = json.loads((out / "receipts.json").read_text())
            self.assertEqual(
                [(r["name"], r["http_status"], r["file"]) for r in records],
                [("info_pepe", 429, None), ("info_pepe", 200, "info_pepe.json")],
            )
            self.assertIn("(failed)", (out / "SOURCE.md").read_text())


class CommittedFixturesTest(unittest.TestCase):
    """The fixtures in the repository are real keyless responses whose bodies still match their receipts."""

    def setUp(self):
        self.dir = ROOT / config.get(config.load(), "fixtures.keyless_dir")
        self.records = json.loads((self.dir / "receipts.json").read_text())

    def test_every_configured_fixture_exists_once_and_matches_its_receipt(self):
        names = [e["name"] for e in config.get(config.load(), "fixtures.keyless")]
        fetched = [r for r in self.records if r["file"]]
        self.assertEqual(sorted(r["name"] for r in fetched), sorted(names))
        for rec in self.records:
            self.assertEqual(rec["mode"], "keyless")
            self.assertNotIn("raw_path", rec)
        for rec in fetched:
            self.assertEqual(rec["http_status"], 200, rec["name"])
            raw = (self.dir / rec["file"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), rec["fixture_sha256"], rec["file"])
            self.assertNotIn(b"token_address", raw)
            # v3 listings sends error_code as the string "0"; receipts normalise it to an integer.
            self.assertEqual(receipts.parse_status(raw)[1], 0, rec["name"])
            self.assertEqual(rec["error_code"], 0, rec["name"])

    def test_receipts_are_paced_at_least_the_keyless_interval_apart(self):
        from aktuari.config import parse_utc

        interval = config.get(config.load(), "api.keyless_min_interval_seconds")
        times = sorted(parse_utc(r["fetched_at"]) for r in self.records)
        gaps = [(b - a).total_seconds() for a, b in zip(times, times[1:], strict=False)]
        # fetched_at is the send time; allow 50 ms for wall clock versus monotonic clock.
        self.assertTrue(all(gap >= interval - 0.05 for gap in gaps), gaps)


if __name__ == "__main__":
    unittest.main()
