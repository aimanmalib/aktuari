"""Monthly rank of each asset and the chance of leaving the ranking within a year (ADR 0034).

The named cases use the ids of four real assets (1 BTC, 4195 FTT, 1513 BitConnect, 20314 LUNA) on a synthetic
twelve-month store whose ranks are made up for the test, shaped like their stories: a coin at #1 throughout, a coin
still listed whose rank collapsed, a coin that left the ranking, a coin with months missing."""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config, lifetable, rank_history, rankings
from aktuari.receipts import Receipt
from aktuari.site import build, pages_lifetable, rankchart
from aktuari.store import Store
from tests.test_lifetable import catalogue, small_config
from tests.test_site import small, small_catalogue

BTC, FTT, BITCONNECT, LUNA = 1, 4195, 1513, 20314
# Rank per month of 2020 (index 0 = January); None = missing from that month's snapshot.
SERIES = {
    BTC: [1] * 12,
    FTT: [80, 40, 25, 21, 30, 45, 90, 160, 220, 300, 340, 369],
    BITCONNECT: [72, 28, 15, 7, 300, 671] + [None] * 6,
    LUNA: [None, None, None, 2808, 220, 101, None, None, 124, 130, 200, 638],
}


def save(store: Store, cfg: dict, day: str, rows: list[tuple[int, int]], at: str = "2026-12-06T13:00:00Z") -> None:
    api = cfg["api"]["rankings"]
    body = json.dumps({"status": {"error_code": 0}, "data": [{"id": i, "cmc_rank": r} for i, r in rows]}).encode()
    store.save(
        Receipt(
            endpoint=api["path"],
            params={"date": day, "limit": str(api["limit"]), "start": "1"},
            fetched_at=at,
            http_status=200,
            credit_count=1,
            error_code=None,
            error_message=None,
            sha256=hashlib.sha256(body).hexdigest(),
            bytes=len(body),
            mode="keyed",
            attempt=1,
        ),
        body,
    )


class Named(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = small_config()
        root = Path(tmp.name)
        self.store = Store(root / "r.sqlite", root / "raw")
        self.addCleanup(self.store.close)
        for m, day in enumerate(rankings.month_dates(self.cfg)):
            save(self.store, self.cfg, day, [(i, s[m]) for i, s in SERIES.items() if s[m]])
        rows = [(i, "active", "native") for i in (BTC, FTT, LUNA)] + [(BITCONNECT, "untracked", "ethereum")]
        self.doc = lifetable.compute(self.store, catalogue(rows), self.cfg)
        self.doc["ranks"] = rank_history.compute(self.store, self.cfg, self.doc)
        self.history = rank_history.History(self.doc, self.cfg)

    def test_series_from_first_to_last_ranked_month(self):
        self.assertEqual(self.history.series(BTC), (0, [1] * 12))
        self.assertEqual(self.history.series(BITCONNECT), (0, [72, 28, 15, 7, 300, 671]))
        # LUNA enters in April and is missing in July and August: zeros, not a shorter series.
        self.assertEqual(self.history.series(LUNA), (3, [2808, 220, 101, 0, 0, 124, 130, 200, 638]))
        self.assertEqual(rank_history.check(self.doc), [])

    def test_btc_ranked_first_throughout(self):
        self.assertEqual(
            self.history.facts(BTC),
            {"peak": 1, "peak_month": "2020-01", "last_rank": 1, "last_month": "2020-12", "ranked_now": True},
        )

    def test_ftt_still_ranked_but_its_fall_shows(self):
        facts = self.history.facts(FTT)
        self.assertEqual((facts["peak"], facts["peak_month"]), (21, "2020-04"))
        self.assertTrue(facts["ranked_now"])
        self.assertEqual(facts["last_rank"], 369)

    def test_bitconnect_left_the_ranking(self):
        facts = self.history.facts(BITCONNECT)
        self.assertEqual((facts["peak"], facts["peak_month"]), (7, "2020-04"))
        self.assertFalse(facts["ranked_now"])
        self.assertEqual((facts["last_rank"], facts["last_month"]), (671, "2020-06"))

    def test_luna_peak_is_the_best_rank_not_the_first(self):
        facts = self.history.facts(LUNA)
        self.assertEqual((facts["peak"], facts["peak_month"]), (101, "2020-06"))

    def test_ranks_reused_only_for_the_same_bodies(self):
        previous = dict(self.doc, ranks=rank_history.part([[BTC, 0, [2] * 12]]))
        self.assertEqual(rank_history.compute(self.store, self.cfg, self.doc, previous), previous["ranks"])
        save(self.store, self.cfg, "2020-12-01", [(BTC, 1)], at="2026-12-07T00:00:00Z")
        fresh = lifetable.compute(self.store, catalogue([(BTC, "active", "native")]), self.cfg)
        self.assertNotEqual(rank_history.compute(self.store, self.cfg, fresh, previous), previous["ranks"])

    def test_check_refuses_ranks_that_do_not_match_the_spell(self):
        broken = dict(self.doc, ranks=rank_history.part([[FTT, 0, SERIES[FTT][:5]], [99, 0, [1]]]))
        problems = rank_history.check(broken)
        self.assertTrue(any("4195" in p for p in problems))
        self.assertTrue(any("99" in p for p in problems))


class ExitChances(unittest.TestCase):
    def test_conditional_share_without_censoring(self):
        """With every asset exited, q at age a is the share of those ranked >= a months that left by a - 1 + w."""
        cfg = config.load()
        cfg["life_table"]["min_at_risk"] = 5
        cfg["rank_chart"]["exit_window_months"] = 3
        durations = [1, 2, 2, 3, 4, 5, 6, 6, 7, 8, 9, 10, 12, 14, 15, 18, 20, 22]
        last = 60
        assets = [[i, 1, d, d, 0] for i, d in enumerate(durations)]  # first = 1, last = d: exited long before 60
        doc = {"dates": [f"m{i}" for i in range(last + 1)], "assets": assets}
        chances = rank_history.exit_chances(doc, cfg)
        for age, (q, lo, hi, at_risk) in chances.items():
            alive = [d for d in durations if d >= age]
            left = [d for d in alive if d <= age - 1 + 3]
            self.assertAlmostEqual(q, round(len(left) / len(alive), 4), places=4, msg=f"age {age}")
            self.assertLessEqual(lo, q)
            self.assertGreaterEqual(hi, q)
            self.assertGreaterEqual(at_risk, 5)
        # Ages stop once fewer than min_at_risk assets are still at risk at the end of the window.
        self.assertEqual(max(chances), max(a for a in range(1, 30) if sum(d >= a + 2 for d in durations) >= 5))


class Chart(unittest.TestCase):
    def test_missing_months_are_gaps_and_a_lone_month_is_a_tick(self):
        frame = rankchart.Frame(12, 20000)
        path = rankchart.line_path(frame, 0, [5, 6, 0, 0, 9, 0, 10, 11])
        self.assertEqual(path.count("M"), 3)
        self.assertIn(f"M{frame.x(4) - 2} {frame.y(9)}h4", path)  # the lone month (rank 9)
        self.assertLess(frame.y(1), frame.y(10), "rank 1 is at the top")
        self.assertEqual(frame.y(20000), frame.y(50000), "ranks past max_rank sit on the floor")

    def test_a_peak_on_the_top_line_is_labelled_in_the_top_margin(self):
        frame = rankchart.Frame(164, 20000)
        x, y, rest = rankchart.label_at(frame, frame.x(0), frame.y(1))
        self.assertEqual(y, frame.top, "on the top line, raised by dy into the margin, not under the dot")
        self.assertIn('dx="2em"', rest, "past the gridline's own #1 at the left end")
        x, y, rest = rankchart.label_at(frame, frame.x(80), frame.y(40))
        self.assertEqual((x, y), (frame.x(80), frame.y(40) - 8))
        self.assertIn('text-anchor="middle"', rest)

    def test_relative_steps_land_on_the_frame_points(self):
        frame = rankchart.Frame(164, 20000)
        series = [1, 1, 2, 7, 30, 30, 400, 9000, 0, 12]
        path = rankchart.line_path(frame, 3, series)
        self.assertNotIn(".", path, "whole units only")
        points, x, y = [], 0, 0
        for cmd, args in re.findall(r"([MlhH])([-0-9 ]+)", path):
            nums = [int(v) for v in args.split()]
            if cmd == "M":
                x, y = nums
            elif cmd == "l":
                x, y = x + nums[0], y + nums[1]
            else:
                x += nums[0]
            points.append((x, y))
        expected = [(frame.x(3 + i), frame.y(r)) for i, r in enumerate(series[:8])]
        self.assertEqual(points[:8], expected)


class OnTheSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.life = json.loads((config.ROOT / config.get(cls.cfg, "paths.fixture_life_table")).read_text("utf-8"))
        cls.catalogue = small_catalogue(cls.cfg)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, model, cls.out, assets_document=cls.catalogue, life_document=cls.life)
        cls.view = pages_lifetable.Life(cls.life, cls.cfg)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def paged_with_ranks(self) -> int:
        statuses = {row[0]: row[3] for row in self.catalogue["rows"]}
        return next(i for i in self.view.ranks.by_id if statuses.get(i) in ("active", "inactive"))

    def test_static_page_draws_the_line_and_names_the_peak(self):
        asset_id = self.paged_with_ranks()
        page = (self.out / "aset" / str(asset_id) / "index.html").read_text("utf-8")
        facts = self.view.ranks.facts(asset_id)
        self.assertEqual(page.count('class="rank-line"'), 1)
        self.assertEqual(page.count('<svg class="rank"'), 1, "one chart per page; the viewBox scales")
        self.assertIn(f"#{facts['peak']:,}</a>, in {facts['peak_month']}", page)
        ms = (self.out / "ms" / "aset" / str(asset_id) / "index.html").read_text("utf-8")
        self.assertIn("Kedudukan tertinggi", ms)

    def test_client_page_gets_the_frame_and_the_sentences(self):
        page = (self.out / "aset" / "index.html").read_text("utf-8")
        self.assertRegex(page, r'<section class="rank-history"[^>]* hidden>')
        self.assertNotIn('class="rank-line"', page)
        data = json.loads(re.search(r'class="client-data">(.*?)</script>', page, re.S).group(1))
        self.assertEqual(set(data["rank"]["text"]), {"peak", "now", "last", "exit", "exit_few"})
        self.assertEqual(len(data["rank"]["dates"]), len(self.life["dates"]))

    def test_life_index_carries_ranks_only_for_assets_without_a_page(self):
        statuses = {row[0]: row[3] for row in self.catalogue["rows"]}
        folder = self.out / "indeks" / config.get(self.cfg, "life_table.index_dir")
        rows = [r for f in folder.glob("*.json") for r in json.loads(f.read_text("utf-8"))["rows"]]
        with_ranks = [r for r in rows if len(r) == 7]
        self.assertTrue(with_ranks)
        self.assertTrue(all(statuses.get(r[0]) not in ("active", "inactive") for r in with_ranks))
        for r in with_ranks:
            self.assertEqual(r[6], self.view.ranks.series(r[0])[1])


if __name__ == "__main__":
    unittest.main()
