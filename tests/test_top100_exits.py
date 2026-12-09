"""The coins behind the first rank-band cell (ADR 0052): by hand on small rank series, the list is exactly the assets
with an event in that cell of `rank_hazard.observations`, the config cap, and the section in both languages. Fixtures
only, no API call."""

from __future__ import annotations

import copy
import dataclasses
import re
import unittest

from aktuari import config, i18n, rank_hazard
from aktuari.site import pages_lifetable, pages_rankbands, top100_exits
from aktuari.site.context import Context
from aktuari.site.fmt import Text, integer
from tests.test_rank_hazard import FTX, document, settings
from tests.test_site import small
from tests.test_site_lifetable import load_life, text


class ByHand(unittest.TestCase):
    def listed(self, rows):
        return {r["id"]: r for r in top100_exits.compute(document(rows), settings())}

    def test_ftx_is_listed_with_its_first_best_and_last_month(self):
        # Ranked #50 for 20 months from snapshot 10: t = 20 (age 10) is the first event in the top band, first year.
        self.assertEqual(self.listed([FTX])[4195], {"id": 4195, "first": 10, "best": 50, "last": 29})

    def test_best_rank_is_read_up_to_leaving_only(self):
        # #80 then #40 for a year, gone 3 months, back at #1: the return is not part of this exit.
        row = (9, 10, [80] * 6 + [40] * 6 + [0, 0, 0] + [1] * 20)
        self.assertEqual(self.listed([row])[9], {"id": 9, "first": 10, "best": 40, "last": 21})

    def test_leaving_later_in_life_or_from_a_lower_band_or_a_gap_is_not_listed(self):
        rows = [
            (5, 10, [50] * 30),  # leaves at age 29: not the first age band
            (6, 10, [300] * 8),  # leaves from #101-#500
            (7, 10, [50] * 5 + [0, 0] + [50] * 30),  # two months missing, back: did not leave
        ]
        self.assertEqual(self.listed(rows), {})

    def test_order_is_best_rank_first(self):
        found = top100_exits.compute(document([(3, 10, [90] * 4), FTX, (2, 11, [10] * 3)]), settings())
        self.assertEqual([r["id"] for r in found], [2, 4195, 3])


class Catalogued:
    """The two things the list reads from `catalogue.Assets`: rows by id, and whether a row has a static page."""

    def __init__(self, by_id: dict):
        self.by_id = by_id

    def has_page(self, _row: dict) -> bool:
        return True


class OnTheFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.life = load_life(cls.cfg)

    def test_the_list_is_the_assets_with_an_event_in_the_first_cell(self):
        found = top100_exits.compute(self.life, self.cfg)
        events = {a for a, _t, b, g, e in rank_hazard.observations(self.life, self.cfg) if (b, g) == (0, 0) and e}
        self.assertTrue(events)
        self.assertEqual({r["id"] for r in found}, events)
        self.assertEqual(len(found), len(events))

    def ctx(self, code: str, cfg: dict | None = None) -> Context:
        cfg = cfg or self.cfg
        model = small(
            __import__("aktuari.site.build", fromlist=["load_model"]).load_model(
                config.ROOT / config.get(cfg, "paths.fixture_model")
            )
        )
        view = pages_lifetable.Life(self.life, cfg)
        return Context(Text(code, i18n.load(code)), cfg, model, config.ROOT, (), life=view)

    def test_the_section_links_every_listed_asset_in_both_languages(self):
        n = len(top100_exits.compute(self.life, self.cfg))
        words = (("en", "coins that left from the first cell"), ("ms", "syiling yang keluar daripada sel pertama"))
        for code, word in words:
            page = pages_rankbands.section(self.ctx(code))
            self.assertIn('id="top100-exits"', page)
            self.assertIn(word, text(page))
            start = page.index('id="top100-exits"')
            part = page[start : page.index("</details>", start)]
            self.assertEqual(part.count('<tr><th scope="row">'), n)

    def test_a_catalogued_asset_links_to_its_page_and_an_unknown_id_is_plain_text(self):
        first, second = top100_exits.compute(self.life, self.cfg)[:2]
        row = {"id": first["id"], "name": "Some Coin", "symbol": "SOME"}
        ctx = dataclasses.replace(self.ctx("en"), assets=Catalogued({first["id"]: row}))
        page = top100_exits.section(ctx, rank_hazard.compute(self.life, self.cfg))
        self.assertIn(f'<a href="/aset/{first["id"]}/">Some Coin</a> <small>SOME</small>', page)
        self.assertIn(f'<span class="muted">Asset id {second["id"]}</span>', page)

    def test_the_config_cap_limits_the_rows_not_the_count(self):
        cfg = copy.deepcopy(self.cfg)
        n = len(top100_exits.compute(self.life, cfg))
        cfg["rank_hazard"]["top_exits_max"] = 1
        page = top100_exits.section(self.ctx("en", cfg), rank_hazard.compute(self.life, cfg))
        self.assertEqual(page.count('<tr><th scope="row">'), 1)
        self.assertIn(f"The {n} coins that left from the first cell", text(page))
        if n > 1:
            self.assertIn("The 1 with the best rank are listed here.", text(page))

    def test_the_rate_is_given_as_months_of_the_cell_not_as_a_share_of_coins(self):
        table = rank_hazard.compute(self.life, self.cfg)
        cell = next(r for r in table["cells"] if r[0] == 0 and r[1] == 0 and r[5] is not None)
        n = len(top100_exits.compute(self.life, self.cfg))
        rate = pages_rankbands.pct(cell[5])
        for code, months in (("en", "months"), ("ms", "bulan")):
            page = top100_exits.section(self.ctx(code), table)
            words = text(page)
            self.assertIn(f"{integer(cell[3])} ", words)
            self.assertIn(f"{integer(cell[2])} {months}", words)
            self.assertIn(f'href="#{pages_rankbands.ANCHOR}"', page)
            self.assertNotRegex(words, rf"{n} (of the|daripada) {integer(cell[4])} [^.]*{re.escape(rate)}%")
            self.assertNotIn("table above", words)
            self.assertNotIn("jadual di atas", words)


if __name__ == "__main__":
    unittest.main()
