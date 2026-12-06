"""Monthly rankings at full depth (ADR 0028): dates, pages by `start`, the credit cap, resuming, and that these
receipts stay in their own store, apart from the top-100 fate table. No network: a routing stand-in answers."""

import contextlib
import io
import json
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock

from aktuari import config, rankings
from aktuari.cli import main
from aktuari.cmc import Client, CMCError
from aktuari.store import Store
from tests.cmc_fake import FAKE_KEY, FakeClock, envelope


class Listings:
    """Answers listings/historical by date with `sizes[date]` ranked rows, paged by start/limit, one credit per
    started 100 rows (scaled by `per_credit`); key info and info-by-symbol too."""

    def __init__(self, cfg, sizes, *, refuse=(), fail_after=None, missing=()):
        self.cfg, self.sizes, self.refuse, self.fail_after = cfg, sizes, set(refuse), fail_after
        self.missing = set(missing)  # (date, cmc_rank) rows CMC leaves out of an answer
        self.calls: list[dict] = []

    def __call__(self, request, timeout):
        url = urllib.parse.urlsplit(request.full_url)
        query = dict(urllib.parse.parse_qsl(url.query))
        self.calls.append({"path": url.path, **query})
        rank = self.cfg["api"]["rankings"]
        if url.path == self.cfg["proof"]["key_info_endpoint"]:
            return self._reply({"usage": {"current_month": {"credits_used": len(self.calls)}}}, 0)
        if url.path == rank["info_check"]["path"]:
            return self._reply({"BTC": [{"id": 1, "symbol": "BTC"}, {"id": 2, "symbol": "BTC"}]}, 1)
        assert url.path == rank["path"], url.path
        pages = sum(1 for c in self.calls if c["path"] == rank["path"])
        if self.fail_after is not None and pages > self.fail_after:
            return self._error(500, "busy")
        if query["date"] in self.refuse:
            return self._error(400, "Your plan does not allow this date.")
        start, limit = int(query["start"]), int(query["limit"])
        size = self.sizes.get(query["date"], 0)
        span = range(start, min(size, start + limit - 1) + 1)
        rows = [{"id": i, "cmc_rank": i, "d": query["date"]} for i in span if (query["date"], i) not in self.missing]
        per = self.cfg["api"]["credits"]["historical_per_credit"]
        return self._reply(rows, max(1, -(-len(rows) // per)))

    def _reply(self, data, credits):
        body = json.dumps(envelope(data, credit_count=credits)).encode()
        return contextlib.nullcontext(mock.Mock(status=200, read=lambda: body))

    def _error(self, status, message):
        body = json.dumps(envelope(None, credit_count=0, error_code=status, error_message=message)).encode()
        return urllib.error.HTTPError("http://x", status, "error", {}, io.BytesIO(body))

    def pages(self):
        return [(c["date"], int(c["start"])) for c in self.calls if c["path"] == self.cfg["api"]["rankings"]["path"]]


class RankingsCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = config.load()
        self.cfg["api"]["rankings"].update(first_date="2013-11-01", last_date="2014-02-01", limit=3, credit_cap=100)
        self.cfg["api"]["retry"]["max_attempts"] = 1
        self.cfg["api"]["credits"]["historical_per_credit"] = 1
        self.store = Store(self.root / "r.sqlite", self.root / "r")
        self.addCleanup(self.store.close)

    def run_ranker(self, sizes, **kw):
        routes = Listings(self.cfg, sizes, **kw)
        clock = FakeClock()
        client = Client(self.cfg, FAKE_KEY, store=self.store, sleep=clock.sleep, clock=clock.clock, opener=routes)
        ranker = rankings.Ranker(client, self.cfg)
        return ranker, routes


class DatesTest(RankingsCase):
    def test_first_day_of_every_month_both_ends_included(self):
        self.assertEqual(rankings.month_dates(self.cfg), ["2013-11-01", "2013-12-01", "2014-01-01", "2014-02-01"])

    def test_the_live_config_asks_for_164_months(self):
        days = rankings.month_dates(config.load())
        self.assertEqual((len(days), days[0], days[-1]), (164, "2013-05-01", "2026-12-01"))

    def test_next_start_pages_until_a_short_page(self):
        P = rankings.Page
        pages = {("d", 1): P(3, 3), ("d", 4): P(3, 6), ("d", 7): P(1, 7), ("e", 1): P(3, 3)}
        self.assertIsNone(rankings.next_start(self.cfg, "d", pages))
        self.assertEqual(rankings.next_start(self.cfg, "e", pages), 4)
        self.assertEqual(rankings.next_start(self.cfg, "f", pages), 1)
        self.cfg["api"]["rankings"]["paginate"] = False
        self.assertIsNone(rankings.next_start(self.cfg, "e", pages), "one page per date when paging is off")

    def test_pages_stop_at_max_pages_per_date(self):
        self.cfg["api"]["rankings"]["max_pages_per_date"] = 2
        P = rankings.Page
        self.assertIsNone(rankings.next_start(self.cfg, "d", {("d", 1): P(3, 3), ("d", 4): P(3, 6)}))

    def test_a_short_page_that_reaches_its_last_rank_is_not_the_end(self):
        # Measured on CMC: 2023-05-01 answered start=1, limit=5000 with 4,998 rows whose top cmc_rank is 5000.
        P = rankings.Page
        self.cfg["api"]["rankings"]["limit"] = 5000
        self.assertEqual(rankings.next_start(self.cfg, "d", {("d", 1): P(4998, 5000)}), 5001)
        # 2024-08-01 start=5001: 4,000 rows with top rank 10,070, past the page's last rank 10,000.
        pages = {("d", 1): P(5000, 5000), ("d", 5001): P(4000, 10070)}
        self.assertEqual(rankings.next_start(self.cfg, "d", pages), 10001)
        self.assertIsNone(rankings.next_start(self.cfg, "d", {**pages, ("d", 10001): P(70, 10070)}))
        self.assertIsNone(rankings.next_start(self.cfg, "d", {("d", 1): P(4998, 4998)}), "short and below: last")
        self.assertIsNone(rankings.next_start(self.cfg, "d", {("d", 1): P(5000, 5000), ("d", 5001): P(0, 0)}))

    def test_page_of_reads_rows_and_top_rank(self):
        self.assertEqual(rankings.page_of([{"cmc_rank": 4}, {"cmc_rank": 9}, {"id": 1}]), rankings.Page(3, 9))
        self.assertEqual(rankings.page_of(None), rankings.Page(0, 0))


class RunTest(RankingsCase):
    SIZES = {"2013-11-01": 2, "2013-12-01": 3, "2014-01-01": 7, "2014-02-01": 0}

    def test_every_page_once_with_receipts_in_the_rankings_store(self):
        ranker, routes = self.run_ranker(self.SIZES)
        summary = ranker.run()
        expected = [
            ("2013-11-01", 1),
            ("2013-12-01", 1),
            ("2013-12-01", 4),
            ("2014-01-01", 1),
            ("2014-01-01", 4),
            ("2014-01-01", 7),
            ("2014-02-01", 1),
        ]
        self.assertEqual(routes.pages(), expected)
        self.assertEqual((summary.dates_done, summary.dates), (4, 4))
        self.assertEqual([c["path"] for c in routes.calls][0], self.cfg["proof"]["key_info_endpoint"])
        self.assertEqual([c["path"] for c in routes.calls][-1], self.cfg["proof"]["key_info_endpoint"])
        self.assertEqual(set(summary.key_info), {"before", "after"})
        self.assertTrue(summary.info_check.startswith("sent"))
        stored = self.store.receipts(self.cfg["api"]["rankings"]["path"])
        self.assertEqual(len(stored), len(expected))
        self.assertEqual(stored[0].params, {"date": "2013-11-01", "limit": "3", "start": "1"})
        self.assertEqual(summary.credits_run, sum(r.credit_count for r in self.store.receipts()))

    def test_rows_left_out_of_a_page_do_not_end_the_date(self):
        # 2014-01-01 has 7 ranks; CMC leaves rank 2 out of the first page, which comes back 2 rows of 3.
        ranker, routes = self.run_ranker(self.SIZES, missing={("2014-01-01", 2)})
        ranker.run()
        self.assertEqual([p for p in routes.pages() if p[0] == "2014-01-01"], [("2014-01-01", s) for s in (1, 4, 7)])

    def test_a_second_run_sends_no_page_again(self):
        self.run_ranker(self.SIZES)[0].run()
        ranker, routes = self.run_ranker(self.SIZES)
        summary = ranker.run()
        self.assertEqual((routes.pages(), summary.info_check), ([], "stored"))
        self.assertEqual(summary.dates_done, 4)

    def test_a_failed_run_resumes_where_it_stopped(self):
        ranker, routes = self.run_ranker(self.SIZES, fail_after=3)
        with self.assertRaises(CMCError):
            ranker.run()
        self.assertEqual(routes.pages()[:3], [("2013-11-01", 1), ("2013-12-01", 1), ("2013-12-01", 4)])
        ranker, routes = self.run_ranker(self.SIZES)
        ranker.run()
        self.assertEqual(routes.pages()[0], ("2014-01-01", 1))

    def test_stops_before_a_call_that_could_pass_the_credit_cap(self):
        # Each page may cost limit / per_credit = 3 credits; the first three pages report 2, 3 and 1 (6 in all),
        # so a fourth could reach 9: past a cap of 8, it is not sent.
        self.cfg["api"]["rankings"]["credit_cap"] = 8
        ranker, routes = self.run_ranker(self.SIZES)
        summary = ranker.run()
        self.assertEqual(len(routes.pages()), 3)
        self.assertEqual(summary.stopped_at_cap, ("2014-01-01", 1))
        self.assertLessEqual(sum(r.credit_count or 0 for r in self.store.receipts()), 10)
        ranker, routes = self.run_ranker(self.SIZES)
        self.assertEqual((ranker.run().stopped_at_cap, routes.pages()), (("2014-01-01", 1), []), "cap counts stored")

    def test_a_refused_date_is_a_receipt_and_is_skipped(self):
        ranker, routes = self.run_ranker(self.SIZES, refuse={"2013-11-01"})
        summary = ranker.run()
        self.assertEqual(summary.refused, ["2013-11-01"])
        self.assertEqual(routes.pages()[1], ("2013-12-01", 1))
        ranker, routes = self.run_ranker(self.SIZES)
        ranker.run()
        self.assertNotIn(("2013-11-01", 1), routes.pages(), "a stored refusal is not asked again")

    def test_probe_reads_the_rows_after_the_first_page(self):
        self.cfg["api"]["rankings"]["probe_date"] = "2014-01-01"
        ranker, routes = self.run_ranker(self.SIZES)
        self.assertEqual(rankings.probe(ranker.client, self.cfg), 3)
        self.assertEqual(routes.pages(), [("2014-01-01", 4)])

    def test_dry_run_sends_nothing(self):
        summary = rankings.dry_run(self.store, self.cfg)
        self.assertEqual(
            (len(summary.pages_fetched), summary.credits_run, summary.info_check), (4, 4 * 3 + 1, "would be sent")
        )


class ReportTest(RankingsCase):
    def test_report_counts_rows_pages_and_credits_from_the_store(self):
        from tools import rankings_report

        self.run_ranker(RunTest.SIZES)[0].run()
        self.cfg["paths"].update(rankings_database=str(self.root / "r.sqlite"), rankings_raw_dir=str(self.root / "r"))
        found = rankings_report.report(self.cfg)
        self.assertEqual((found["dates_done"], found["pages_200"]), (4, 7))
        self.assertEqual(found["per_date"]["2014-01-01"], {"pages": 3, "rows": 7})
        self.assertEqual(found["credits_from_receipts"], sum(r.credit_count or 0 for r in self.store.receipts()))
        self.assertEqual(found["info_check"]["credits"], 1)

    def test_a_missing_store_is_not_created(self):
        from tools import rankings_report

        self.cfg["paths"]["rankings_database"] = str(self.root / "none.sqlite")
        with self.assertRaises(SystemExit):
            rankings_report.report(self.cfg)
        self.assertFalse((self.root / "none.sqlite").exists())


class CliTest(unittest.TestCase):
    def test_rankings_dry_run_uses_its_own_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = config.load()
            cfg["paths"].update(
                database=f"{tmp}/main.sqlite",
                raw_dir=f"{tmp}/main",
                rankings_database=f"{tmp}/rank.sqlite",
                rankings_raw_dir=f"{tmp}/rank",
            )
            path = Path(tmp) / "c.json"
            path.write_text(json.dumps(cfg))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["--config", str(path), "ambil", "--rankings", "--dry-run"]), 0)
            self.assertIn("dates done 0/164", out.getvalue())
            self.assertTrue((Path(tmp) / "rank.sqlite").exists())
            self.assertFalse((Path(tmp) / "main.sqlite").exists(), "the main store is not touched")


if __name__ == "__main__":
    unittest.main()
