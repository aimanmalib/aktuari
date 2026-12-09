"""Where they were 12 months later (ADR 0051): hand-counted outcomes, the four shares of every cell add up to 100%,
the "left the ranking" share is the rank-band rate of the same cell, the site's table and card part, and the recount
from raw pages agrees and names a change. Fixtures only, no API call."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from aktuari import config, i18n, lifetable, rank_hazard, rank_history, rank_outcomes
from aktuari.site import likethis, outcomes, pages_lifetable
from aktuari.site.context import Context
from aktuari.site.fmt import Text
from aktuari.store import Store
from tests.test_lifetable import catalogue, save_page, small_config
from tests.test_rank_hazard import FTX, document, settings
from tests.test_site import small
from tests.test_site_lifetable import load_life, text

GONE, LOWER, SAME, HIGHER = range(4)


def kinds(rows, cfg=None) -> dict[int, list[int]]:
    """{asset id: [outcome per observation, in snapshot order]}."""
    out: dict[int, list[int]] = {}
    for asset_id, _band, _age, kind in rank_outcomes.observations(document(rows), cfg or settings()):
        out.setdefault(asset_id, []).append(kind)
    return out


class ByHand(unittest.TestCase):
    def test_4195_stays_in_its_band_until_it_leaves(self):
        # Ranked #50 at snapshots 10..29: t = 10..19 still has a ranked month in t+10..t+12 (same band), t >= 20 not.
        self.assertEqual(kinds([FTX])[4195], [SAME] * 10 + [GONE] * 10)

    def test_a_fall_and_a_rise_are_read_from_the_rank_at_the_end_of_the_window(self):
        found = kinds([(5, 10, [50] * 12 + [700] * 30), (6, 10, [700] * 12 + [50] * 30)])
        self.assertEqual(found[5][0], LOWER)  # #50 at t=10, #700 at t+12: a lower band (larger rank numbers)
        self.assertEqual(found[6][0], HIGHER)
        self.assertEqual(found[5][12], SAME)  # #700 at t=22 and t+12

    def test_missing_only_at_the_end_reads_the_latest_ranked_month_of_the_last_m(self):
        # Snapshot 22 (= t+12 for t=10) is missing; snapshot 21 holds #700, so the asset fell, it did not leave.
        found = kinds([(8, 10, [50] * 11 + [700] + [0] + [50] * 30)])
        self.assertEqual(found[8][0], LOWER)

    def test_observations_are_exactly_those_of_the_rank_band_table(self):
        rows = [FTX, (5, 10, [50] * 12 + [700] * 30), (7, 10, [700] * 10 + [0, 0, 0] + [700] * 30)]
        cfg = settings()
        mine = [(a, b, g, k == GONE) for a, b, g, k in rank_outcomes.observations(document(rows), cfg)]
        theirs = [(a, b, g, e) for a, _t, b, g, e in rank_hazard.observations(document(rows), cfg)]
        self.assertEqual(mine, theirs)


class OnTheFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.life = load_life(cls.cfg)
        cls.found = rank_outcomes.compute(cls.life, cls.cfg)
        cls.rates = {(r[0], r[1]): r for r in rank_hazard.compute(cls.life, cls.cfg)["cells"]}

    def test_the_fixture_has_cells_with_shares(self):
        self.assertTrue([r for r in self.found["cells"] if r[5] is not None])

    def test_four_shares_add_up_to_100_percent_in_every_cell(self):
        for row in self.found["cells"] + [[None, *r] for r in self.found["by_band"]]:
            if row[5] is not None:
                self.assertAlmostEqual(sum(row[5]), 1.0, places=12, msg=row[:2])
                self.assertEqual(sum(row[4]), row[2])

    def test_the_left_share_is_the_cell_rate_and_numbers_appear_together(self):
        for band, age, n, assets, counts, shares in self.found["cells"]:
            rate = self.rates[(band, age)]
            self.assertEqual((n, assets, counts[GONE]), (rate[2], rate[4], rate[3]))
            self.assertEqual(shares is None, rate[5] is None)
            if shares is not None:
                self.assertAlmostEqual(shares[GONE], rate[5], places=12)

    def test_by_band_pools_every_age_of_the_band(self):
        for band, n, _assets, counts, _shares in self.found["by_band"]:
            cells = [r for r in self.found["cells"] if r[0] == band]
            self.assertEqual(n, sum(r[2] for r in cells))
            self.assertEqual(counts, [sum(r[4][k] for r in cells) for k in range(4)])

    def ctx(self, code: str) -> Context:
        model = small(
            __import__("aktuari.site.build", fromlist=["load_model"]).load_model(
                config.ROOT / config.get(self.cfg, "paths.fixture_model")
            )
        )
        view = pages_lifetable.Life(self.life, self.cfg)
        return Context(Text(code, i18n.load(code)), self.cfg, model, config.ROOT, (), life=view)

    def test_the_life_table_page_holds_the_table_in_both_languages(self):
        for code, word in (("en", "Left the ranking"), ("ms", "Keluar ranking")):
            page = outcomes.section(self.ctx(code))
            self.assertIn('id="rank-outcomes"', page)
            self.assertIn(word, text(page))
            rows = [r for r in self.found["by_band"] if r[4] is not None]
            self.assertEqual(page.count('<tr><th scope="row">'), len(rows))
            self.assertIn("–", page)  # the top band cannot rise, the open last band cannot fall

    def test_the_card_part_is_the_cell_of_the_card(self):
        ctx = self.ctx("en")
        row = next(r for r in self.found["cells"] if r[5] is not None)
        part = outcomes.card_part(ctx, row[0], row[1])
        self.assertIn('class="like-outcomes"', part)
        self.assertIn(f"{outcomes.pct(row[5][GONE])}%", text(part))
        self.assertIn("Where coins like this one were 12 months later:", text(part))
        self.assertEqual(outcomes.card_part(ctx, 99, 99), "")
        self.assertIn('data-isi="like-outcomes"', likethis.client_shell(ctx))
        data = outcomes.client_data(ctx)
        key = f"{row[0]},{row[1]}"
        self.assertEqual(data["cells"][key][GONE], outcomes.pct(row[5][GONE]))
        self.assertAlmostEqual(sum(data["widths"][key]), 100, delta=0.05)


class Recount(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.cfg = small_config(first="2019-01-01", last="2020-12-01")
        self.cfg["paths"].update({"rankings_database": str(root / "r.sqlite"), "rankings_raw_dir": str(root / "raw")})
        self.cfg["rank_hazard"].update({"window_months": 6, "rank_bands": [1, 3], "min_assets": 1})
        self.cfg["life_table"].update({"exit_after_missing": 2, "min_cohort": 1, "min_at_risk": 1})
        store = Store(root / "r.sqlite", root / "raw")
        self.addCleanup(store.close)
        from aktuari import rankings

        for m, day in enumerate(rankings.month_dates(self.cfg)):
            ids = [1] + ([2] if 2 <= m <= 12 else []) + ([3] if m >= 4 else []) + ([4] if 3 <= m <= 20 else [])
            if m >= 10:  # 3 rises to #1, 1 falls behind it
                ids = [3] + [i for i in ids if i != 3]
            save_page(store, self.cfg, day, ids)
        self.table = lifetable.compute(store, catalogue([(i, "active", "native") for i in (1, 2, 3, 4)]), self.cfg)
        self.table["ranks"] = rank_history.compute(store, self.cfg, self.table)
        self.args = (root / "r.sqlite", root / "raw")

    def test_recount_from_raw_pages_agrees_and_names_a_change(self):
        from tools import recompute_outcomes

        summary = recompute_outcomes.run(self.cfg, self.table, *self.args)
        self.assertEqual(summary["differences"], [])
        found = rank_outcomes.compute(self.table, self.cfg)
        self.assertEqual(
            sorted({k for r in found["cells"] for k, c in enumerate(r[4]) if c}), [GONE, LOWER, SAME, HIGHER]
        )
        changed = copy.deepcopy(self.table)
        row = next(r for r in changed["ranks"]["rows"] if r[0] == 2)
        row[2][-1] = 0  # one month dropped from the published ranks
        self.assertTrue(recompute_outcomes.run(self.cfg, changed, *self.args)["differences"])


if __name__ == "__main__":
    unittest.main()
