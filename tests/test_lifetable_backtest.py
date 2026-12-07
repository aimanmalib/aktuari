"""Walk-forward test of the life table (ADR 0035): forecasts only from what was seen before each entry year."""

from __future__ import annotations

import copy
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config, lifetable_backtest
from aktuari.site import build

MONTHS = 24


def months_from(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def dates(first=(2013, 5), last=(2020, 12)) -> list[str]:
    out, (y, m) = [], first
    while (y, m) <= last:
        out.append(months_from(y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def document(assets: list[tuple[int, int, list[int]]], days: list[str], overall: float = 0.5) -> dict:
    """A life-table document from (id, first index, ranks from first to last) rows."""
    rows = []
    for asset_id, first, ranks in assets:
        ranked = [first + i for i, r in enumerate(ranks) if r]
        gap = max((b - a - 1 for a, b in zip(ranked, ranked[1:], strict=False)), default=0)
        rows.append([asset_id, first, ranked[-1], len(ranked), gap])
    return {
        "dates": days,
        "fields": ["id", "first", "last", "ranked", "gap"],
        "assets": rows,
        "ranks": {"fields": ["id", "first", "ranks"], "rows": [list(a) for a in assets]},
        "all": {"horizons": [{"months": MONTHS, "s": overall}]},
    }


def cohort(start_id: int, first: int, stayers: int, leavers: int, last: int) -> list:
    """`stayers` ranked from `first` to `last`, `leavers` ranked six months and then gone."""
    out = [(start_id + i, first, [5] * (last - first + 1)) for i in range(stayers)]
    out += [(start_id + stayers + i, first, [7] * 6) for i in range(leavers)]
    return out


def small_cfg() -> dict:
    cfg = config.load()
    cfg["life_table"].update({"min_cohort": 4, "min_at_risk": 2})
    cfg["life_table"]["backtest"]["months"] = MONTHS
    return cfg


class Backtest(unittest.TestCase):
    def setUp(self):
        self.cfg = small_cfg()
        self.days = dates()
        self.last = len(self.days) - 1
        at = {d: i for i, d in enumerate(self.days)}
        # 2014: 30 of 40 stay; 2016: 10 of 40 stay; 2017: 20 of 40 stay. Leavers are ranked six months.
        self.assets = (
            cohort(100, at["2014-01"], 30, 10, self.last)
            + cohort(200, at["2016-01"], 10, 30, self.last)
            + cohort(300, at["2017-01"], 20, 20, self.last)
        )
        self.doc = document(self.assets, self.days)

    def years(self, doc=None) -> dict:
        found = lifetable_backtest.compute(doc or self.doc, self.cfg)
        return {y["year"]: y for y in found["years"]}

    def test_forecast_is_the_earlier_rate(self):
        years = self.years()
        # 2016 sees only 2014: 30 of 40 still ranked past 24 months on 2015-12.
        # 2017 sees 2014 and 2016 on 2016-12: at six months 40 of 80 left (10 of 2014, 30 of 2016); the 2016 stayers
        # are censored at 12; the 2014 stayers go on, so S(24) = 1/2.
        self.assertEqual(years["2016"]["per"], 750)
        self.assertEqual(years["2016"]["actual"], 250)
        self.assertEqual(years["2016"]["side"], "below")
        self.assertEqual(years["2016"]["cut"], "2015-12")
        self.assertEqual(years["2016"]["seen_from"], 40)
        self.assertEqual(years["2017"]["seen_from"], 80)
        self.assertEqual(years["2017"]["per"], 500)
        self.assertEqual(years["2017"]["actual"], 500)
        self.assertEqual(years["2017"]["side"], "inside")

    def test_no_data_from_the_year_or_after_is_read(self):
        """Leak test: change everything at or after the cut, the forecast for that year must not move."""
        cut = self.days.index("2016-12")
        before = lifetable_backtest.forecast(self.doc, cut, self.cfg)
        actual = self.years()["2017"]["actual"]
        # The year itself and later: every asset leaves at once. Earlier assets: one more month after the cut, then
        # gone.
        rows = [
            (asset_id, first, [9] if first > cut else ranks[: cut - first + 1] + [9])
            for asset_id, first, ranks in copy.deepcopy(self.doc)["ranks"]["rows"]
        ]
        after_doc = document(rows, self.days)
        after = lifetable_backtest.forecast(after_doc, cut, self.cfg)
        self.assertEqual(after, before)
        # The change was real: what happened to 2017 is now different.
        self.assertNotEqual(self.years(after_doc)["2017"]["actual"], actual)

    def test_an_exit_seen_only_later_counts_as_gone_at_the_cut(self):
        """An asset missing for the last three snapshots before the cut looked gone then, even if it came back."""
        cut = self.days.index("2016-12")
        first = self.days.index("2015-01")
        ranks = [3] * (cut - 4 - first + 1) + [0, 0, 0, 0] + [3] * 10
        durations, exited = lifetable_backtest.watched(document([(1, first, ranks)], self.days), cut, self.cfg)
        self.assertEqual((durations, exited), ([cut - 4 - first + 1], [True]))
        durations, exited = lifetable_backtest.watched(document([(1, first, ranks)], self.days), cut - 3, self.cfg)
        self.assertEqual(exited, [False])

    def test_years_not_known_yet_or_too_small_are_not_scored(self):
        at = {d: i for i, d in enumerate(self.days)}
        young = cohort(400, at["2020-01"], 40, 0, self.last)  # 12 months watched: not known at 24
        small = cohort(500, at["2015-03"], 1, 1, self.last)  # 2 assets: below min_cohort
        years = self.years(document(self.assets + young + small, self.days))
        self.assertNotIn("2020", years)
        self.assertNotIn("2015", years)
        self.assertNotIn("2014", years)  # nothing earlier to forecast from

    def test_brier_scores(self):
        found = lifetable_backtest.compute(self.doc, self.cfg)
        y16, y17 = self.years()["2016"], self.years()["2017"]
        self.assertEqual(found["n"], 80)
        # 2016: forecast .75, 10 stayed 30 left; 2017: forecast .5, 20 stayed 20 left.
        walk = (10 * 0.25**2 + 30 * 0.75**2 + 40 * 0.5**2) / 80
        self.assertAlmostEqual(found["brier"]["walk_forward"], round(walk, 4))
        self.assertAlmostEqual(found["brier"]["overall"], 0.25)
        own = (40 * 0.25 * 0.75 + 40 * 0.5 * 0.5) / 80
        self.assertAlmostEqual(found["brier"]["own"], round(own, 4))
        self.assertEqual((found["below"], found["inside"], found["above"]), (1, 1, 0))
        self.assertIsNone(found["since"])  # the last year is inside the band
        self.assertEqual((y16["side"], y17["side"]), ("below", "inside"))

    def test_no_ranks_part_means_no_section(self):
        doc = dict(self.doc, ranks={"rows": []})
        self.assertIsNone(lifetable_backtest.compute(doc, self.cfg))


class Page(unittest.TestCase):
    def test_section_in_both_languages_matches_the_numbers(self):
        from tests.test_site import small, small_catalogue
        from tests.test_site_lifetable import load_life

        cfg = config.load()
        cfg["life_table"]["enabled"] = True
        life = load_life(cfg)
        found = lifetable_backtest.compute(life, cfg)
        self.assertIsNotNone(found)
        model = small(build.load_model(config.ROOT / config.get(cfg, "paths.fixture_model")))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            build.build(cfg, model, out, assets_document=small_catalogue(cfg), life_document=life)
            for prefix in ("", "ms/"):
                page = (out / prefix / "jadual-hayat" / "index.html").read_text("utf-8")
                self.assertIn('id="walk-forward"', page)
                section = page[page.index('aria-labelledby="walk-forward"') :]
                section = section[: section.index("</section>")]
                self.assertEqual(len(re.findall(r"<tbody>.*?</tbody>", section, re.S)), 1)
                self.assertEqual(section.count('<th scope="row">'), len(found["years"]))
                self.assertIn(f"{found['brier']['walk_forward']:.4f}", section)


if __name__ == "__main__":
    unittest.main()
