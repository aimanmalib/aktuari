"""Assets ranked in the first monthly ranking and still ranked today (ADR 0049), such as BTC (id 1) and LTC (id 2).

Their age is only known to be at least the months since the first ranking, so their card, search index rate and list
check rate are the cell of their rank band today at that age, which in a 2013-05..2026-12 store is the last, open age
band. The rank-band table itself still leaves them out (ADR 0038): it is the same with and without them. An asset of the
first ranking that is not ranked today still has no rate. Built from the synthetic fixtures with ids 1-3 moved into the
first snapshot."""

from __future__ import annotations

import copy
import json
import unittest

from aktuari import config, i18n, rank_hazard
from aktuari.catalogue import Assets
from aktuari.site import build, likethis, pages_lifetable, pages_rankbands, search_index
from aktuari.site.context import Context
from aktuari.site.fmt import Text
from tests.test_site import small, small_catalogue
from tests.test_site_lifetable import load_life, text

SENTENCE = "Ranked since before the first monthly ranking (2013-05), so for at least 163 months."


def first_snapshot(life: dict, ranks: dict[int, tuple[int, int]]) -> dict:
    """The fixture with each id ranked from the first snapshot to `last` at rank `rank`: {id: (rank, last)}."""
    doc = copy.deepcopy(life)
    doc["assets"] = [r for r in doc["assets"] if r[0] not in ranks]
    doc["ranks"]["rows"] = [r for r in doc["ranks"]["rows"] if r[0] not in ranks]
    for asset_id, (rank, last) in ranks.items():
        doc["assets"].append([asset_id, 0, last, last + 1, 0])
        doc["ranks"]["rows"].append([asset_id, 0, [rank] * (last + 1)])
    return doc


class FirstRanking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.cfg["rank_hazard"]["min_assets"] = 5  # so the top band x last age band has a number in the small fixture
        base = load_life(cls.cfg)
        cls.last = len(base["dates"]) - 1
        cls.without = first_snapshot(base, {})
        for asset_id in (1, 2, 3):
            cls.without["assets"] = [r for r in cls.without["assets"] if r[0] != asset_id]
            cls.without["ranks"]["rows"] = [r for r in cls.without["ranks"]["rows"] if r[0] != asset_id]
        # BTC rank 1 and LTC rank 20 ranked through today; id 3 left five rankings ago
        cls.life = first_snapshot(base, {1: (1, cls.last), 2: (20, cls.last), 3: (300, cls.last - 5)})
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))

    def ctx(self, code: str = "en") -> Context:
        view = pages_lifetable.Life(self.life, self.cfg)
        return Context(Text(code, i18n.load(code)), self.cfg, self.model, config.ROOT, (), life=view)

    def last_band_cell(self, ctx: Context, rank: int) -> dict:
        table = pages_rankbands.found(ctx)
        band = rank_hazard.band_index(rank, table["rank_bands"])
        row = next(r for r in table["cells"] if r[0] == band and r[1] == len(table["age_bands_months"]) - 1)
        self.assertIsNotNone(row[5])
        return dict(zip(("band", "age", "observations", "events", "assets", "rate", "lo", "hi"), row, strict=True))

    def test_hazard_table_is_the_same_with_and_without_first_ranking_assets(self):
        self.assertEqual(rank_hazard.compute(self.life, self.cfg), rank_hazard.compute(self.without, self.cfg))

    def test_btc_and_ltc_get_the_cell_of_their_band_today_at_the_last_age_band(self):
        ctx = self.ctx()
        for asset_id, rank in ((1, 1), (2, 20)):
            why, cell, months = likethis.reason(ctx, asset_id)
            self.assertEqual(why, "")
            self.assertEqual(months, 163)
            expected = self.last_band_cell(ctx, rank)
            self.assertEqual(cell, expected)
            card = text(likethis.card(ctx, asset_id))
            self.assertIn(f"{pages_rankbands.pct(expected['rate'])}%", card)
            self.assertIn(SENTENCE, card)
            self.assertIn("48 months or more", card)
            self.assertNotIn("No rate", card)

    def test_first_ranking_asset_not_ranked_today_has_no_rate(self):
        ctx = self.ctx()
        why, cell, _ = likethis.reason(ctx, 3)
        self.assertIsNone(cell)
        self.assertIn("it is not in the latest monthly ranking", why)
        self.assertNotIn("Ranked since before", text(likethis.card(ctx, 3)))

    def test_search_index_and_list_check_carry_the_same_rate(self):
        ctx = self.ctx()
        table = pages_rankbands.found(ctx)
        cell = self.last_band_cell(ctx, 1)
        self.assertEqual(search_index._rank_now(ctx.life, 1, table), [1, "2026-12", pages_rankbands.pct(cell["rate"])])
        self.assertEqual(search_index._rank_now(ctx.life, 3, table), [0, "", ""])
        files = search_index.render(_assets(self.cfg), ctx.life)
        rows = [r for f in files.values() for r in json.loads(f)["rows"] if r and r[0] == 1 and len(r) == 9]
        self.assertEqual(rows[0][8], pages_rankbands.pct(cell["rate"]))

    def test_sentence_in_both_languages_and_in_the_client_data(self):
        self.assertIn("sekurang-kurangnya 163 bulan", text(likethis.card(self.ctx("ms"), 1)))
        data = likethis.client_data(self.ctx())
        self.assertIn("{months}", data["text"]["first_ranking"])
        self.assertNotIn("none_before", data["text"])
        self.assertIn('data-isi="like-first"', likethis.client_shell(self.ctx()))


def _assets(cfg: dict) -> Assets:
    return Assets(small_catalogue(cfg), cfg)


if __name__ == "__main__":
    unittest.main()
