"""Historical listings for the fate table (PRD K5.3, K8): dates, the plan window, fetching once, refusals, receipts.

Runs against the routing stand-in of tests.test_fetch (no network); `TODAY` is fixed so the dates do not move.
"""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from aktuari import compute, config, fetch, history, snapshot
from aktuari.cmc import Client
from aktuari.site import build
from tests.cmc_fake import FAKE_KEY, FakeClock
from tests.test_fetch import TODAY, FetchTestCase, Routes

RECENT = ["2025-12-01"] + [f"2026-{m:02d}-01" for m in range(1, 12)]


class DatesTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load()
        self.cfg["api"]["listings_historical"]["plan_history_months"] = 12  # the Basic plan's window

    def test_months_before_clamps_to_a_shorter_month(self):
        self.assertEqual(history.months_before(date(2026, 3, 31), 1), date(2026, 2, 28))
        self.assertEqual(history.months_before(date(2026, 1, 15), 13), date(2024, 12, 15))

    def test_semiannual_and_recent_monthly_dates_before_today(self):
        days = history.snapshot_dates(self.cfg, TODAY)
        self.assertEqual(days[0], "2014-01-01")
        self.assertIn("2020-07-01", days)
        self.assertTrue(set(RECENT) <= set(days))
        self.assertNotIn("2025-11-01", days, "only recent_months months back")
        self.assertEqual(days, sorted(set(days)))
        self.assertTrue(all(d < TODAY.isoformat() for d in days))
        self.assertNotIn("2026-12-01", history.snapshot_dates(self.cfg, date(2026, 12, 1)), "not today itself")

    def test_the_plan_window_leaves_out_older_dates(self):
        self.assertEqual(history.wanted(self.cfg, TODAY, set()), RECENT)
        self.assertEqual(history.wanted(self.cfg, TODAY, {"2026-01-01"}), [d for d in RECENT if d != "2026-01-01"])
        self.cfg["api"]["listings_historical"]["plan_history_months"] = None
        self.assertEqual(len(history.wanted(self.cfg, TODAY, set())), len(history.snapshot_dates(self.cfg, TODAY)))

    def test_rank_order_with_unranked_rows_last(self):
        rows = [{"id": 5, "cmc_rank": 2}, {"id": 9}, {"id": 3, "cmc_rank": 1}, {"id": 1, "cmc_rank": None}, "x"]
        self.assertEqual(history.ranked_ids(rows), [3, 5, 1, 9])


class FetchHistoryTest(FetchTestCase):
    def historical_calls(self, routes) -> int:
        return routes.paths.count(self.cfg["api"]["listings_historical"]["path"])

    def test_each_date_is_fetched_once(self):
        summary, routes = self.run_fetch()
        self.assertEqual(summary.history_fetched, RECENT)
        self.assertEqual(self.historical_calls(routes), len(RECENT))
        self.assertIn(f"historical listings: fetched {len(RECENT)}, refused 0", summary.lines())
        summary, routes = self.run_fetch(fetch.BASIC)
        self.assertEqual((summary.history_fetched, self.historical_calls(routes)), ([], 0))

    def test_history_only_run_calls_nothing_else(self):
        routes = Routes(self.cfg, self.lists)
        clock = FakeClock()
        client = Client(self.cfg, FAKE_KEY, store=self.store, sleep=clock.sleep, clock=clock.clock, opener=routes)
        summary = fetch.Fetcher(client, self.cfg, fetch.EVENT, today=TODAY).run_history(None)
        key_info = self.cfg["proof"]["key_info_endpoint"]
        self.assertEqual(set(routes.paths), {key_info, self.cfg["api"]["listings_historical"]["path"]})
        self.assertEqual((summary.history_fetched, summary.calls), (RECENT, len(RECENT) + 2))

    def test_a_refused_date_is_a_receipt_not_a_failed_run(self):
        self.cfg["api"]["listings_historical"]["plan_history_months"] = None
        summary, routes = self.run_fetch()
        self.assertEqual(summary.history_fetched, RECENT)
        self.assertTrue(summary.history_refused)
        self.assertTrue(all(d <= routes.history_from for d in summary.history_refused))
        refused = [
            r for r in self.store.receipts(self.cfg["api"]["listings_historical"]["path"]) if r.http_status == 400
        ]
        self.assertEqual(len(refused), len(summary.history_refused))
        self.assertEqual(summary.calls, len(routes.paths))
        self.assertEqual([h["date"] for h in snapshot.read(self.store, self.cfg).history], RECENT)

    def test_dry_run_counts_missing_dates(self):
        self.run_fetch()
        previous = snapshot.read(self.store, self.cfg)
        stored = fetch.dry_run(self.cfg, fetch.EVENT, previous, today=TODAY)
        previous.history = previous.history[:-2]
        missing = fetch.dry_run(self.cfg, fetch.EVENT, previous, today=TODAY)
        self.assertEqual(missing.history_fetched, RECENT[-2:])
        self.assertEqual((missing.calls - stored.calls, missing.credits - stored.credits), (2, 2))

    def test_fate_table_from_the_store_links_each_row_to_its_receipt(self):
        self.run_fetch()
        snap = snapshot.read(self.store, self.cfg)
        self.assertEqual(snap.history[0]["ids"][:2], [11, 1], "rank order, not the order of the answer")
        document, _, _ = compute.compute(self.store, self.cfg)
        table = document["fate"]
        self.assertEqual([r["date"] for r in table["rows"]], RECENT)
        self.assertEqual(table["window_months"], 12)
        used = {r["sha256"] for r in document["receipts"]}
        first = table["rows"][0]
        self.assertIn(first["receipt"], used)
        self.assertEqual((first["n"], first["inactive"], first["active"]), (8, 1, 7))
        # The receipts page lists one call per endpoint here, yet keeps every call the fate table links to.
        cfg = {**self.cfg, "receipts": {**self.cfg["receipts"], "rows_per_endpoint": 1}}
        with tempfile.TemporaryDirectory() as tmp:
            build.build(cfg, document, Path(tmp) / "s")
            page = (Path(tmp) / "s" / "nasib" / "index.html").read_text(encoding="utf-8")
            page_ms = (Path(tmp) / "s" / "ms" / "nasib" / "index.html").read_text(encoding="utf-8")
            receipts = (Path(tmp) / "s" / "resit" / "index.html").read_text(encoding="utf-8")
        for row in table["rows"]:
            self.assertIn(f'<tr id="r-{row["receipt"][:12]}">', receipts, row["date"])
        self.assertIn(f'href="/resit/#r-{first["receipt"][:12]}">{first["date"]}</a>', page)
        self.assertIn(f'href="/ms/resit/#r-{first["receipt"][:12]}">{first["date"]}</a>', page_ms)
        self.assertIn("last 12 months only, so this table starts at 2025-12-01", page)
