"""Live-call credit floor after close (ADR 0032): read from config, and sized against the Basic month."""

import tempfile
import time
import unittest
from pathlib import Path

from aktuari import config
from aktuari import proof as proofmod
from aktuari.store import Store
from tests.cmc_fake import FAKE_KEY, FakeCMC, fake_config
from tests.test_proof import info_reply, key_info


class FloorSizeTest(unittest.TestCase):
    def test_floor_covers_the_basic_refreshes_and_leaves_the_live_call_on(self):
        size = proofmod.basic_refresh_need(config.load())
        self.assertGreaterEqual(size["floor"], size["need"], size)
        self.assertLess(size["floor"], size["left_at_basic"], size)

    def test_need_counts_every_day_to_the_monthly_reset(self):
        cfg = config.load()
        cfg["refresh"].update(basic_from="2026-12-09T23:59:00Z", basic_daily_credit_budget=25)
        cfg["proof"].update(
            global_per_minute=6,
            key_info_seconds=3600,
            shutdown_below_monthly_credits=1000,
            basic_monthly_credits=15000,
            month_used_at_basic=11200,
        )
        size = proofmod.basic_refresh_need(cfg)
        self.assertEqual((size["runs"], size["refresh"], size["between_checks"]), (23, 575, 360))
        self.assertEqual((size["need"], size["left_at_basic"], size["room"]), (935, 3800, 2800))

    def test_the_previous_floor_would_have_switched_the_live_call_off(self):
        cfg = config.load()
        cfg["refresh"]["basic_daily_credit_budget"] = 300
        cfg["proof"]["shutdown_below_monthly_credits"] = 7000
        size = proofmod.basic_refresh_need(cfg)
        self.assertGreater(size["need"], size["floor"])
        self.assertGreater(size["floor"], size["left_at_basic"])


class FloorFromConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def lookup(self, credits_left: int) -> tuple[int, dict]:
        with FakeCMC([key_info(credits_left), info_reply()]) as fake:
            root = Path(self.tmp.name)
            proof = proofmod.Proof(
                fake_config(fake.url),
                FAKE_KEY,
                store_factory=lambda: Store(root / "proof.sqlite", root / "raw"),
                wall=time.time,
                client_kwargs={"sleep": lambda s: None},
            )
            return proof.lookup("1", "198.51.100.7")

    def test_at_the_floor_the_call_is_live(self):
        floor = config.get(config.load(), "proof.shutdown_below_monthly_credits")
        status, doc = self.lookup(floor)
        self.assertEqual((status, doc["source"]), (200, "live"))

    def test_below_the_floor_no_call_is_made(self):
        floor = config.get(config.load(), "proof.shutdown_below_monthly_credits")
        status, doc = self.lookup(floor - 1)
        self.assertEqual((status, doc["reason"]), (503, "credit_floor"))


if __name__ == "__main__":
    unittest.main()
