"""Leaving the ranking within a year by rank band and age (ADR 0038): hand-counted fixtures, no API call."""

from __future__ import annotations

import copy
import unittest

from aktuari import config, rank_hazard
from aktuari.share import wilson


def dates(first=(2013, 5), last=(2020, 12)) -> list[str]:
    out, (y, m) = [], first
    while (y, m) <= last:
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def document(rows: list[tuple[int, int, list[int]]], days: list[str] | None = None) -> dict:
    return {"dates": days or dates(), "ranks": {"fields": ["id", "first", "ranks"], "rows": [list(r) for r in rows]}}


def settings(min_assets: int = 1) -> dict:
    cfg = copy.deepcopy(config.load())
    cfg["rank_hazard"].update(
        {"window_months": 12, "rank_bands": [1, 101, 501], "age_bands_months": [0, 12], "min_assets": min_assets}
    )
    cfg["life_table"]["exit_after_missing"] = 3
    cfg["life_table"]["exclude_first_snapshot"] = True
    return cfg


# FTX Token's shape, shortened: ranked #50 for 20 months from snapshot 10, then gone for good.
FTX = (4195, 10, [50] * 20)


class BandsTest(unittest.TestCase):
    def test_a_value_goes_to_the_band_of_the_largest_lower_bound_at_or_below_it(self):
        bounds = [1, 101, 501]
        self.assertEqual([rank_hazard.band_index(r, bounds) for r in (1, 100, 101, 500, 501, 9999)], [0, 0, 1, 1, 2, 2])

    def test_config_rejects_bands_that_do_not_start_at_one_or_do_not_rise(self):
        cfg = settings()
        self.assertEqual(rank_hazard.config_errors(cfg), [])
        cfg["rank_hazard"]["rank_bands"] = [0, 100]
        cfg["rank_hazard"]["age_bands_months"] = [0, 24, 12]
        self.assertEqual(len(rank_hazard.config_errors(cfg)), 2)
        self.assertEqual(rank_hazard.config_errors(config.load()), [])


class ObservationsTest(unittest.TestCase):
    def test_4195_is_counted_by_hand_in_its_rank_band_and_age_band(self):
        obs = rank_hazard.observations(document([FTX]), settings())
        # Ranked at snapshots 10..29; every one has snapshot t + 12 in the data (last index 91).
        self.assertEqual([o[1] for o in obs], list(range(10, 30)))
        self.assertTrue(all(o[0] == 4195 and o[2] == 0 for o in obs))
        # Age = t - 10: months 0..11 in the first age band, 12..19 in the second.
        self.assertEqual([o[3] for o in obs], [0] * 12 + [1] * 8)
        # Left within 12 months = missing from snapshots t+10..t+12, i.e. t + 10 >= 30: from t = 20 on.
        self.assertEqual([o[4] for o in obs], [False] * 10 + [True] * 10)
        table = rank_hazard.cells(obs, settings())
        self.assertEqual((table[(0, 0)]["observations"], table[(0, 0)]["events"]), (12, 2))
        self.assertEqual((table[(0, 1)]["observations"], table[(0, 1)]["events"]), (8, 8))

    def test_an_asset_back_by_the_end_of_the_window_did_not_leave(self):
        gap = (7, 10, [700] * 10 + [0, 0, 0] + [700] * 30)
        obs = {o[1]: o for o in rank_hazard.observations(document([gap]), settings())}
        self.assertTrue(obs[10][4])  # missing at t+10..t+12 (snapshots 20-22): out at the end of its window
        self.assertFalse(obs[11][4])  # ranked again at t+12 (snapshot 23)
        self.assertEqual(obs[10][2], 2)  # rank 700 is in the third band
        self.assertNotIn(20, obs)  # missing months are not observations

    def test_the_first_snapshot_and_outcomes_not_yet_known_are_left_out(self):
        days = dates()
        first_snapshot = (1, 0, [10] * 40)
        late = (2, len(days) - 5, [10] * 5)
        obs = rank_hazard.observations(document([first_snapshot, late], days), settings())
        self.assertEqual(obs, [])

    def test_nothing_after_the_horizon_is_read(self):
        cfg = settings()
        before = rank_hazard.observations(document([FTX]), cfg, horizon=35)
        changed = rank_hazard.observations(document([(4195, 10, [50] * 20 + [0] * 6 + [9] * 40)]), cfg, horizon=35)
        self.assertEqual(before, changed)
        self.assertEqual(max(o[1] for o in before), 35 - 12)


class CellsTest(unittest.TestCase):
    def test_the_interval_counts_different_assets_not_observations(self):
        rows = [FTX, (5, 10, [60] * 20)]
        table = rank_hazard.cells(rank_hazard.observations(document(rows), settings()), settings())
        cell = table[(0, 0)]
        self.assertEqual((cell["observations"], cell["events"], cell["assets"]), (24, 4, 2))
        self.assertAlmostEqual(cell["rate"], 4 / 24)
        self.assertEqual((cell["lo"], cell["hi"]), wilson(4 / 24 * 2, 2, 0.95)[1:])
        by_observation = wilson(4, 24, 0.95)
        self.assertLess(cell["lo"], by_observation[1])
        self.assertGreater(cell["hi"], by_observation[2])

    def test_a_cell_with_too_few_different_assets_has_no_number(self):
        table = rank_hazard.cells(rank_hazard.observations(document([FTX]), settings(2)), settings(2))
        self.assertIsNone(table[(0, 0)]["rate"])
        found = rank_hazard.compute(document([FTX]), settings(2))
        self.assertIsNone(rank_hazard.lookup(found, 50, 3))
        found = rank_hazard.compute(document([FTX]), settings(1))
        self.assertEqual(rank_hazard.lookup(found, 21, 3)["events"], 2)
        self.assertEqual(rank_hazard.lookup(found, 369, 3), None)


def cohort(start_id: int, first: int, stayers: int, leavers: int, length: int = 40) -> list:
    """`stayers` ranked #300 for `length` months, `leavers` ranked #300 for 6 months and then gone."""
    out = [(start_id + i, first, [300] * length) for i in range(stayers)]
    return out + [(start_id + stayers + i, first, [300] * 6) for i in range(leavers)]


class WalkForwardTest(unittest.TestCase):
    def setUp(self):
        self.days = dates(last=(2019, 12))
        self.start_2017 = self.days.index("2017-01")

    def rows(self, after_cut: int) -> list:
        # Earlier assets: a third leave. 2017 assets: `after_cut` of 6 leave (only seen from 2017 on).
        return cohort(100, 2, 4, 2) + cohort(200, 14, 4, 2) + cohort(300, self.start_2017, 6 - after_cut, after_cut)

    def year(self, found: dict, year: str) -> dict:
        return next(y for y in found["years"] if y["year"] == year)

    def test_the_forecast_for_a_year_reads_nothing_from_that_year_or_later(self):
        cfg = settings()
        one = rank_hazard.backtest(document(self.rows(0), self.days), cfg)
        other = rank_hazard.backtest(document(self.rows(6), self.days), cfg)
        forecast = [r[:5] for r in self.year(one, "2017")["rates"]]
        self.assertEqual(forecast, [r[:5] for r in self.year(other, "2017")["rates"]])
        actual = [r[5] for r in self.year(one, "2017")["rates"]], [r[5] for r in self.year(other, "2017")["rates"]]
        self.assertNotEqual(*actual)
        self.assertEqual(self.year(one, "2017")["cut"], "2016-12")

    def test_years_whose_outcomes_are_not_all_known_are_not_scored(self):
        found = rank_hazard.backtest(document(self.rows(2), self.days), settings())
        self.assertNotIn("2019", [y["year"] for y in found["years"]])
        self.assertNotIn("2013", [y["year"] for y in found["years"]])
        self.assertEqual(found["cells"], found["below"] + found["inside"] + found["above"])

    def test_no_ranks_part_means_no_table(self):
        self.assertIsNone(rank_hazard.compute({"dates": dates(), "ranks": {"rows": []}}, settings()))
        self.assertIsNone(rank_hazard.backtest({"dates": dates()}, settings()))


if __name__ == "__main__":
    unittest.main()
