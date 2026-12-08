"""How good is the rank-band rate (R5, ADR 0046): the `/jadual-hayat/#calibration` section draws the rank-band
walk-forward test (ADR 0038) as rate-from-earlier-years against what happened, one dot per scored rate, with the
counts read from the same test; the "Coins like this one" card links to it. Built from the synthetic fixture."""

from __future__ import annotations

import copy
import re
import unittest

from aktuari import config, i18n, lifetable_backtest, rank_hazard
from aktuari.site import likethis, pages_lifetable, pages_rankbands
from aktuari.site.context import Context
from aktuari.site.fmt import Text
from tests.test_site import small
from tests.test_site_lifetable import load_life, text


def squeeze(html: str) -> str:
    """Page text with spaces next to brackets dropped (the tag stripper leaves them around linked numbers)."""
    return re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", text(html)))


DOT = re.compile(r'<g class="calib-dot calib-(\w+)"><title>(.*?)</title><circle cx="([\d.]+)" cy="([\d.]+)"')


class Calibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        from aktuari.site import build

        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.life = load_life(cls.cfg)
        cls.table = rank_hazard.compute(cls.life, cls.cfg)

    def ctx(self, life: dict | None = None, code: str = "en") -> Context:
        view = pages_lifetable.Life(life or self.life, self.cfg)
        return Context(Text(code, i18n.load(code)), self.cfg, self.model, config.ROOT, (), life=view)

    def test_the_fixture_has_scored_rates_on_every_side_we_draw(self):
        test = self.table["backtest"]
        self.assertGreater(test["cells"], 0)
        self.assertEqual(len(lifetable_backtest.calibration_points(self.table)), test["cells"])

    def test_one_dot_per_scored_rate_and_its_side_from_the_test(self):
        section = lifetable_backtest.calibration(self.ctx())
        self.assertIn('<h2 id="calibration">', section)
        dots = DOT.findall(section)
        test = self.table["backtest"]
        self.assertEqual(len(dots), test["cells"])
        for side in ("inside", "below", "above"):
            self.assertEqual(sum(1 for d in dots if d[0] == side), test[side], side)

    def test_dot_sits_at_forecast_across_and_actual_up(self):
        ctx = self.ctx()
        points = lifetable_backtest.calibration_points(self.table)
        svg = lifetable_backtest.calibration_svg(ctx, self.table, points)
        s = lifetable_backtest.CAL_SHAPE
        x0, x1 = s["left"], s["size"] - s["right"]
        y0, y1 = s["top"] + (x1 - x0), s["top"]
        ticks = re.findall(r'text-anchor="middle">(\d+)%</text>', svg)
        top = int(ticks[-1]) / 100
        self.assertGreaterEqual(top, max(max(p["hi"], p["actual"]) for p in points))
        for side, tip, cx, cy in DOT.findall(svg):
            forecast = float(re.search(r"(?:earlier rate) ([\d.]+)%", tip).group(1)) / 100
            actual = float(re.search(r"happened ([\d.]+)%", tip).group(1)) / 100
            # Rounded to the shown precision (one decimal of a percent below 10%, whole above).
            self.assertAlmostEqual(float(cx), x0 + (x1 - x0) * forecast / top, delta=(x1 - x0) * 0.006 / top + 0.1)
            self.assertAlmostEqual(float(cy), y0 - (y0 - y1) * actual / top, delta=(y0 - y1) * 0.006 / top + 0.1)
            if side == "below":
                self.assertLess(actual, forecast + 0.006)

    def test_counts_in_both_languages_come_from_the_test(self):
        test = self.table["backtest"]
        en = squeeze(lifetable_backtest.calibration(self.ctx()))
        self.assertIn(f"inside the 95% interval of the earlier rate ({test['inside']})", en)
        self.assertIn(f"outside it: {test['below']} lower, {test['above']} higher", en)
        self.assertIn(f"{test['below']} of {test['cells']} yearly rates came in lower", en)
        ms = squeeze(lifetable_backtest.calibration(self.ctx(code="ms")))
        self.assertIn(f"{test['below']} daripada {test['cells']} kadar tahunan", ms)
        self.assertIn("Sejauh mana nombor ini boleh dipercayai?", ms)
        # The "most years fewer left" sentence only when most scored rates came in lower.
        lower = test["below"] > test["inside"] + test["above"]
        self.assertEqual("most years, fewer left than that" in en, lower)

    def test_mostly_lower_sentence_follows_the_counts(self):
        table = copy.deepcopy(self.table)
        table["backtest"].update(below=100, inside=1, above=1, cells=102)
        ctx = self.ctx()
        ctx.life.rank_bands = table
        self.assertIn("most years, fewer left than that", squeeze(lifetable_backtest.calibration(ctx)))

    def test_year_table_rows_add_up_to_the_totals(self):
        section = lifetable_backtest.calibration(self.ctx())
        table = re.search(r'<details class="calib-years">.*?<tbody>(.*?)</tbody>', section, re.S).group(1)
        rows = re.findall(r"<tr>(.*?)</tr>", table)
        self.assertEqual(len(rows), len(self.table["backtest"]["years"]))
        cells = sum(int(re.findall(r"<td>(\d+)</td>", r)[0]) for r in rows)
        self.assertEqual(cells, self.table["backtest"]["cells"])

    def test_life_table_page_carries_it_after_the_rank_bands(self):
        section = pages_rankbands.section(self.ctx())
        self.assertLess(section.index('id="rank-bands"'), section.index('id="calibration"'))

    def test_card_links_to_it_except_on_the_home_hero(self):
        view = pages_lifetable.Life(self.life, self.cfg)
        asset_id = next(r[0] for r in self.life["ranks"]["rows"] if view.ranks.facts(r[0]))
        ctx = self.ctx()
        for compact in (False, True):
            card = likethis.card(ctx, asset_id, compact=compact)
            if 'class="like-q"' not in card:
                continue
            self.assertEqual('href="/jadual-hayat/#calibration"' in card, not compact)
        self.assertIn('href="/jadual-hayat/#calibration"', likethis.client_shell(ctx))

    def test_nothing_without_monthly_ranks(self):
        life = copy.deepcopy(self.life)
        life.pop("ranks")
        ctx = self.ctx(life)
        self.assertEqual(lifetable_backtest.calibration(ctx), "")
        self.assertEqual(lifetable_backtest.calibration_link(ctx), "")


if __name__ == "__main__":
    unittest.main()
