"""Price drawdown and leaving the ranking within a year (ADR 0045): hand-counted fixtures, no API call; and the
`/jadual-hayat/#drawdown` section and the card sentence in both languages, built from the synthetic fixtures."""

from __future__ import annotations

import copy
import gzip
import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from aktuari import config, drawdown, rank_hazard
from aktuari.site import build
from tests.test_rank_hazard import dates, document
from tests.test_site import small, small_catalogue
from tests.test_site_lifetable import load_life


def settings(min_assets: int = 1) -> dict:
    cfg = copy.deepcopy(config.load())
    cfg["rank_hazard"].update(
        {"window_months": 12, "rank_bands": [1, 101, 501], "age_bands_months": [0, 12], "min_assets": min_assets}
    )
    cfg["life_table"].update({"exit_after_missing": 3, "exclude_first_snapshot": True})
    cfg["drawdown"].update({"bands_percent": [0, 50, 90], "min_prior_months": 1})
    return cfg


class BandsAt(unittest.TestCase):
    def setUp(self):
        self.cfg = settings()

    def test_drawdown_is_from_the_highest_price_up_to_that_month(self):
        # 10 -> 4 (60% below 10) -> 1 (90% below) -> 20 (new high) -> 15 (25% below 20).
        got = drawdown.bands_at({3: 10.0, 4: 4.0, 5: 1.0, 6: 20.0, 7: 15.0}, self.cfg)
        self.assertEqual(got, {4: 1, 5: 2, 6: 0, 7: 0})

    def test_a_later_high_is_not_read(self):
        # Sabotage check: a peak taken over the whole series (including later months) would put month 4 at 90%.
        got = drawdown.bands_at({3: 1.0, 4: 1.0, 5: 10.0}, self.cfg)
        self.assertEqual(got[4], 0)

    def test_exactly_ninety_percent_is_in_the_open_band(self):
        self.assertEqual(drawdown.bands_at({0: 1.0, 1: 0.1}, self.cfg), {1: 2})

    def test_the_first_priced_month_and_zero_prices_get_no_band(self):
        cfg = settings()
        cfg["drawdown"]["min_prior_months"] = 2
        self.assertEqual(drawdown.bands_at({0: 5.0, 1: 0.0, 2: 5.0, 3: 2.0}, cfg), {3: 1})

    def test_config_is_checked(self):
        cfg = settings()
        self.assertEqual(drawdown.config_errors(cfg), [])
        for bad in ([50, 90], [0, 90, 50], [0, 100], [], [0, 50.5]):
            cfg["drawdown"]["bands_percent"] = bad
            self.assertTrue(drawdown.config_errors(cfg), bad)
        cfg = settings()
        cfg["drawdown"]["min_prior_months"] = 0
        self.assertTrue(drawdown.config_errors(cfg))


class Table(unittest.TestCase):
    def setUp(self):
        self.cfg = settings()
        # Asset 1: ranked #50 from snapshot 10 to the end, its price halves every month -> deep drawdown, never leaves.
        # Asset 2: ranked #50 for 20 months from snapshot 10, price flat -> no drawdown, leaves.
        days = dates()
        last = len(days) - 1
        self.doc = document([(1, 10, [50] * (last - 10 + 1)), (2, 10, [50] * 20)], days)
        self.prices = {1: {10 + i: 2.0**-i for i in range(last - 9)}, 2: {10 + i: 3.0 for i in range(20)}}
        self.part = drawdown.table(self.doc, self.prices, self.cfg)

    def cell(self, rank_band: int, band: int) -> dict:
        rows = [r for r in self.part["cells"] if r[0] == rank_band and r[1] == band]
        return dict(zip(drawdown.FIELDS, rows[0], strict=True)) if rows else {}

    def test_counts_follow_the_rank_band_table(self):
        obs = rank_hazard.observations(self.doc, self.cfg)
        # Each asset's first month has no earlier price: one observation fewer per asset than the rank-band table.
        self.assertEqual(self.part["observations"], len(obs) - 2)
        flat = self.cell(0, 0)
        self.assertEqual(flat["assets"], 1)
        self.assertEqual(flat["events"], sum(1 for o in obs if o[0] == 2 and o[4]))
        deep = self.cell(0, 2)
        self.assertEqual((deep["assets"], deep["events"]), (1, 0))
        # Months 11-13 of asset 1 are 50%, 75% and 87.5% below month 10: band 1; from month 14 (93.75%) band 2.
        self.assertEqual(self.cell(0, 1)["observations"], 3)

    def test_every_rank_adds_up_the_rank_bands(self):
        for band in range(3):
            total = sum(r[2] for r in self.part["cells"] if r[1] == band)
            self.assertEqual([r[2] for r in self.part["every"] if r[1] == band], [total])

    def test_latest_holds_bands_not_prices(self):
        self.assertEqual(self.part["latest"], [[1, 2]])
        self.assertEqual(set(self.part), {"settings", "fields", "observations", "cells", "every", "latest"})
        kept = {v for row in self.part["cells"] + self.part["every"] for v in row[5:]}
        self.assertFalse(kept & {p for series in self.prices.values() for p in series.values()} - {0.0})
        self.assertEqual(drawdown.latest_bands(self.part), {1: 2})

    def test_lookup_finds_the_cell_of_the_asset_today(self):
        found = drawdown.lookup(self.part, 2, 50, [1, 101, 501])
        self.assertEqual((found["rank_band"], found["drawdown_band"]), (0, 2))
        self.assertIsNone(drawdown.lookup(self.part, None, 50, [1, 101, 501]))

    def test_too_few_assets_gets_no_number(self):
        part = drawdown.table(self.doc, self.prices, settings(min_assets=2))
        self.assertTrue(all(r[5] is None for r in part["cells"]))


class Reuse(unittest.TestCase):
    """`compute` reads the stored bodies once, then reuses the part while the bodies and settings are the same."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = settings()
        self.days = dates()
        self.doc = document([(7, 10, [80, 80, 80])], self.days)
        self.doc["source"] = {"receipts": ["a"]}

    def tearDown(self):
        self.tmp.cleanup()

    def store(self):
        raw, receipts = Path(self.tmp.name), []
        api = self.cfg["api"]["rankings"]
        for i, price in ((10, 4.0), (11, 1.0), (12, 0.2)):
            body = json.dumps({"data": [{"id": 7, "cmc_rank": 80, "quote": {"USD": {"price": price}}}]}).encode()
            (raw / f"{i}.gz").write_bytes(gzip.compress(body))
            params = {"date": f"{self.days[i]}-01", "limit": api["limit"]}
            receipts.append(SimpleNamespace(params=params, raw_path=f"{i}.gz", sha256=hashlib.sha256(body).hexdigest()))

        def read_raw(receipt):
            return gzip.decompress((raw / receipt.raw_path).read_bytes())

        return SimpleNamespace(read_raw=read_raw), receipts

    def test_prices_are_read_from_the_bodies_and_reused(self):
        store, receipts = self.store()
        from aktuari import lifetable

        original = lifetable.ranked_bodies
        lifetable.ranked_bodies = lambda _store, _cfg: receipts
        try:
            prices = drawdown.read_prices(store, receipts, [f"{d}-01" for d in self.days])
            self.assertEqual(prices, {7: {10: 4.0, 11: 1.0, 12: 0.2}})
            part = drawdown.compute(store, self.cfg, self.doc)
            self.assertEqual(part["settings"], drawdown.settings(self.cfg))
            previous = {**self.doc, "drawdown": {**part, "marker": 1}}
            self.assertEqual(drawdown.compute(store, self.cfg, self.doc, previous)["marker"], 1)
            changed = settings()
            changed["drawdown"]["bands_percent"] = [0, 75]
            self.assertNotIn("marker", drawdown.compute(store, changed, self.doc, previous))
        finally:
            lifetable.ranked_bodies = original

    def test_no_part_without_ranks(self):
        self.assertIsNone(drawdown.compute(None, self.cfg, {"dates": self.days, "ranks": {"rows": []}}))


class OnTheSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.life = load_life(cls.cfg)
        cls.catalogue = small_catalogue(cls.cfg)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, model, cls.out, assets_document=cls.catalogue, life_document=cls.life)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_fixture_has_a_drawdown_part(self):
        self.assertTrue(self.life["drawdown"]["every"])
        self.assertTrue(self.life["drawdown"]["latest"])

    def test_life_table_page_has_the_section_in_both_languages(self):
        part = self.life["drawdown"]
        for prefix, words in (("", "Over every rank"), ("ms/", "Merentas semua kedudukan")):
            page = (self.out / f"{prefix}jadual-hayat" / "index.html").read_text("utf-8")
            section = re.search(r'<section aria-labelledby="drawdown">(.*?)</section>', page, re.S).group(1)
            self.assertIn('id="drawdown"', section)
            self.assertIn(words, section)
            rows = len(self.cfg["rank_hazard"]["rank_bands"]) + 1
            self.assertEqual(section.count('<th scope="row">'), rows)
            self.assertEqual(section.count("<td>"), rows * len(part["settings"]["drawdown.bands_percent"]))

    def test_the_card_of_a_ranked_asset_carries_the_sentence(self):
        fields = self.catalogue["fields"]
        ids = {r[fields.index("id")] for r in self.catalogue["rows"]}
        latest = [a for a, _b in self.life["drawdown"]["latest"] if a in ids]
        pages = [self.out / "aset" / str(a) / "index.html" for a in latest]
        pages = [p for p in pages if p.exists()]
        found = [p for p in pages if 'class="rank-band like-dd"' in p.read_text("utf-8")]
        self.assertTrue(found, "no static asset page shows the drawdown sentence")
        self.assertIn("jadual-hayat/#drawdown", found[0].read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
