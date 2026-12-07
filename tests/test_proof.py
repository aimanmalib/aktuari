"""Live proof (PRD K11): cache, per-visitor and global limits, credit floor, cached fallback, key never exposed."""

import gzip
import json
import tempfile
import time
import unittest
from pathlib import Path

from aktuari import config
from aktuari import proof as proofmod
from aktuari.store import Store
from tests.cmc_fake import FAKE_KEY, FakeCMC, envelope, fake_config

FLOOR = config.get(config.load(), "proof.shutdown_below_monthly_credits")

INFO = {
    "1": {
        "id": 1,
        "name": "Sample One",
        "symbol": "S1",
        "date_added": "2013-04-28T00:00:00.000Z",
        "tags": ["mineable"],
        "platform": None,
        "description": "not part of the excerpt",
    }
}


def key_info(credits_left: int) -> tuple[int, dict, dict]:
    return (
        200,
        envelope({"usage": {"current_month": {"credits_used": 5, "credits_left": credits_left}}}, credit_count=0),
        {},
    )


def info_reply(asset_id: str = "1") -> tuple[int, dict, dict]:
    return 200, envelope({asset_id: {**INFO["1"], "id": int(asset_id)}}), {}


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class ProofTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = Clock()

    def make(self, fake: FakeCMC, key: str | None = FAKE_KEY, **overrides) -> proofmod.Proof:
        cfg = fake_config(fake.url)
        cfg["proof"].update(overrides)
        root = Path(self.tmp.name)
        return proofmod.Proof(
            cfg,
            key,
            store_factory=lambda: Store(root / "proof.sqlite", root / "raw"),
            clock=self.clock,
            wall=lambda: time.time() + 600,
            client_kwargs={"sleep": lambda s: None},
        )

    def stored(self) -> tuple[list, str]:
        root = Path(self.tmp.name)
        with Store(root / "proof.sqlite", root / "raw") as store:
            receipts = store.receipts()
            bodies = "".join(store.read_raw(r).decode() for r in receipts)
        return receipts, bodies

    def test_live_answer_has_curl_receipt_and_excerpt_without_the_key(self):
        with FakeCMC([key_info(400000), info_reply()]) as fake:
            status, doc = self.make(fake).lookup("1", "203.0.113.5")
        self.assertEqual(status, 200)
        self.assertEqual(doc["source"], "live")
        self.assertEqual(set(doc["excerpt"]), {"name", "symbol", "date_added", "tags", "platform"})
        self.assertEqual(doc["excerpt"]["symbol"], "S1")
        self.assertIn('"X-CMC_PRO_API_KEY: $CMC_API_KEY"', doc["request"]["curl"])
        self.assertIn("/v2/cryptocurrency/info?id=1", doc["request"]["curl"])
        self.assertEqual(doc["receipt"]["http_status"], 200)
        self.assertEqual(doc["receipt"]["credit_count"], 1)
        self.assertEqual([r["path"].split("?")[0] for r in fake.requests], ["/v1/key/info", "/v2/cryptocurrency/info"])
        self.assertEqual(fake.requests[1]["headers"]["x-cmc_pro_api_key"], FAKE_KEY)
        receipts, bodies = self.stored()
        self.assertEqual([r.endpoint for r in receipts], ["/v1/key/info", "/v2/cryptocurrency/info"])
        self.assertNotIn(FAKE_KEY, json.dumps(doc) + bodies + json.dumps([r.to_dict() for r in receipts]))

    def test_fresh_cache_answers_without_a_call(self):
        with FakeCMC([key_info(400000), info_reply()]) as fake:
            proof = self.make(fake)
            proof.lookup("1", "a")
            self.clock.now += 60
            status, doc = proof.lookup("1", "b")
            self.assertEqual(len(fake.requests), 2)
        self.assertEqual((status, doc["source"], doc["reason"], doc["age_seconds"]), (200, "cached", "fresh_cache", 60))

    def test_per_visitor_limit_then_cached_fallback(self):
        with FakeCMC([key_info(400000), info_reply("1"), info_reply("2")]) as fake:
            proof = self.make(fake, per_ip_per_minute=2, cache_seconds=10)
            self.assertEqual(proof.lookup("1", "v")[1]["source"], "live")
            self.assertEqual(proof.lookup("2", "v")[1]["source"], "live")
            status, doc = proof.lookup("3", "v")
            self.assertEqual((status, doc["reason"]), (429, "rate_limit_ip"))
            self.assertGreaterEqual(doc["retry_after_seconds"], 1)
            self.clock.now += 20  # id 1 is stale now but still the last answer
            status, doc = proof.lookup("1", "v")
            self.assertEqual((status, doc["source"], doc["reason"]), (200, "cached", "rate_limit_ip"))
            self.assertEqual(proof.lookup("3", "other")[0], 200)
            self.clock.now += 60
            self.assertEqual(proof.lookup("4", "v")[1]["source"], "live")

    def test_global_limit(self):
        with FakeCMC([key_info(400000), info_reply()]) as fake:
            proof = self.make(fake, global_per_minute=3)
            for n in range(3):
                self.assertEqual(proof.lookup(str(10 + n), f"v{n}")[0], 200)
            status, doc = proof.lookup("20", "fresh-visitor")
            self.assertEqual((status, doc["reason"], doc["source"]), (429, "rate_limit_global", None))
            self.assertEqual(len(fake.requests), 4)

    def test_credit_floor_stops_live_calls(self):
        with FakeCMC([key_info(FLOOR - 1)]) as fake:
            proof = self.make(fake)
            status, doc = proof.lookup("1", "v")
            self.assertEqual((status, doc["reason"]), (503, "credit_floor"))
            self.assertEqual(proof.lookup("2", "w")[1]["reason"], "credit_floor")
            self.assertEqual([r["path"].split("?")[0] for r in fake.requests], ["/v1/key/info"])

    def test_credit_check_repeats_after_its_interval(self):
        with FakeCMC([key_info(400000), info_reply(), key_info(10), info_reply()]) as fake:
            proof = self.make(fake, key_info_seconds=100)
            self.assertEqual(proof.lookup("1", "v")[0], 200)
            self.clock.now += 1000
            status, doc = proof.lookup("1", "v")
            self.assertEqual((status, doc["source"], doc["reason"]), (200, "cached", "credit_floor"))

    def test_no_key_means_no_call(self):
        with FakeCMC([info_reply()]) as fake:
            status, doc = self.make(fake, key=None).lookup("1", "v")
            self.assertEqual((status, doc["reason"]), (503, "no_key"))
            self.assertEqual(fake.requests, [])

    def test_unknown_id_is_a_404_with_its_receipt(self):
        error = (400, envelope(None, error_code=400, error_message='Invalid value for "id": "999999999"'), {})
        with FakeCMC([key_info(400000), error]) as fake:
            status, doc = self.make(fake).lookup("999999999", "v")
        self.assertEqual((status, doc["reason"]), (404, "unknown_id"))
        self.assertEqual((doc["receipt"]["http_status"], doc["receipt"]["error_code"]), (400, 400))
        self.assertNotIn("excerpt", doc)

    def test_cmc_server_error_is_reported_with_its_receipt(self):
        with FakeCMC([key_info(400000), (500, envelope(None, error_code=500), {})]) as fake:
            status, doc = self.make(fake).lookup("1", "v")
        self.assertEqual((status, doc["reason"]), (502, "cmc_error"))
        self.assertEqual(doc["receipt"]["http_status"], 500)

    def test_cmc_error_falls_back_to_last_answer(self):
        with FakeCMC([key_info(400000), info_reply(), (500, envelope(None, error_code=500), {})]) as fake:
            proof = self.make(fake, cache_seconds=10)
            proof.lookup("1", "v")
            self.clock.now += 61
            status, doc = proof.lookup("1", "v")
        self.assertEqual((status, doc["source"], doc["reason"]), (200, "cached", "cmc_error"))
        self.assertEqual(doc["excerpt"]["symbol"], "S1")

    def test_cache_is_bounded(self):
        with FakeCMC([key_info(400000), info_reply()]) as fake:
            proof = self.make(fake, cache_max_entries=2)
            for n in range(3):
                self.clock.now += 1
                proof.lookup(str(n + 1), f"v{n}")
            self.assertEqual(sorted(proof._cache), ["2", "3"])

    # After a restart the memory cache is empty: a refused call answers from the newest stored receipt for the id.

    def restarted(self, replies: list) -> tuple[int, dict]:
        with FakeCMC([key_info(400000), info_reply()]) as fake:
            self.assertEqual(self.make(fake).lookup("1", "v")[1]["source"], "live")
        with FakeCMC(replies) as fake:
            return self.make(fake).lookup("1", "v")

    def test_credit_floor_after_restart_answers_from_the_store(self):
        status, doc = self.restarted([key_info(FLOOR - 1)])
        self.assertEqual((status, doc["source"], doc["reason"]), (200, "cached", "credit_floor"))
        self.assertEqual(doc["excerpt"]["symbol"], "S1")
        self.assertEqual((doc["receipt"]["http_status"], doc["receipt"]["credit_count"]), (200, 1))
        self.assertGreaterEqual(doc["age_seconds"], 590)

    def test_cmc_429_after_restart_answers_from_the_store(self):
        limited = (429, envelope(None, error_code=1008, error_message="You've exceeded your API Key's rate limit."), {})
        status, doc = self.restarted([key_info(400000), limited])
        self.assertEqual((status, doc["source"], doc["reason"]), (200, "cached", "cmc_error"))
        self.assertEqual(doc["excerpt"]["name"], "Sample One")

    def test_other_ids_and_altered_bodies_are_not_answered(self):
        with FakeCMC([key_info(400000), info_reply()]) as fake:
            self.make(fake).lookup("1", "v")
        with FakeCMC([key_info(FLOOR - 1)]) as fake:
            self.assertEqual(self.make(fake).lookup("2", "v")[0], 503)
        receipts, _ = self.stored()
        raw = (
            Path(self.tmp.name) / "raw" / next(r for r in receipts if r.endpoint == "/v2/cryptocurrency/info").raw_path
        )
        raw.write_bytes(gzip.compress(b'{"data": {"1": {"symbol": "EDITED"}}}'))
        with FakeCMC([key_info(FLOOR - 1)]) as fake:
            self.assertEqual(self.make(fake).lookup("1", "v")[0], 503)


if __name__ == "__main__":
    unittest.main()
