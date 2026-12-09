"""Leaving the ranking by rank band and age on the site (ADR 0039): the `/jadual-hayat/#rank-bands` table in both
languages, the sentence on static asset pages from the cell of the asset's rank TODAY and its age, no sentence where
the cell has no number, and the same table for the client page. Built from the synthetic life-table fixture."""

from __future__ import annotations

import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config, i18n, rank_hazard
from aktuari.site import build, likethis, pages_lifetable, pages_rankbands, rankchart
from aktuari.site.context import Context
from aktuari.site.fmt import Text, integer
from tests.test_site import small, small_catalogue
from tests.test_site_lifetable import load_life, text


class Formatting(unittest.TestCase):
    def test_small_rates_keep_one_decimal(self):
        self.assertEqual(
            [pages_rankbands.pct(v) for v in (0.048, 0.0028, 0.574, 0.1, 0.09996)], ["4.8", "0.3", "57", "10", "10"]
        )


class OnTheSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.life = load_life(cls.cfg)
        cls.catalogue = small_catalogue(cls.cfg)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out, assets_document=cls.catalogue, life_document=cls.life)
        cls.table = rank_hazard.compute(cls.life, cls.cfg)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, path: str) -> str:
        return (self.out / path / "index.html").read_text("utf-8")

    def ctx(self, life: dict | None = None, code: str = "en") -> Context:
        view = pages_lifetable.Life(life or self.life, self.cfg)
        return Context(Text(code, i18n.load(code)), self.cfg, self.model, config.ROOT, (), life=view)

    def test_life_table_page_has_the_band_table_in_both_languages(self):
        bands, ages = len(self.table["rank_bands"]), len(self.table["age_bands_months"])
        test = self.table["backtest"]
        for prefix, words in (("", "Walk-forward test"), ("ms/", "Ujian ke hadapan")):
            page = self.read(f"{prefix}jadual-hayat")
            section = re.search(r'<section aria-labelledby="rank-bands">(.*?)</section>', page, re.S).group(1)
            self.assertIn('id="rank-bands"', section)
            section = section.split('<h3 id="rank-outcomes">')[0]  # the ADR 0051 table follows in the same section
            self.assertEqual(section.count('<th scope="row">'), bands)
            self.assertEqual(section.count('<th scope="col">'), ages + 1)
            self.assertEqual(section.count("<td>"), bands * ages)
            numbered = [c for c in self.table["cells"] if c[5] is not None]
            self.assertEqual(section.count("<small>"), len(numbered))
            self.assertIn(words, text(section))
            self.assertIn(
                f"{test['inside']} of {test['cells']}" if not prefix else f"{test['inside']} daripada", text(section)
            )
        first = numbered[0]
        expected = (
            f"{pages_rankbands.pct(first[5])}% <small>{pages_rankbands.pct(first[6])}–{pages_rankbands.pct(first[7])}"
        )
        self.assertIn(expected, self.read("jadual-hayat"))

    def ranked_now(self, numbered: bool) -> tuple[int, int, int] | None:
        """(id, rank today, age) of an asset with a static page, ranked now, whose cell has (or has no) number."""
        view = pages_lifetable.Life(self.life, self.cfg)
        for row in self.catalogue["rows"]:
            spell = view.spell(row[0]) if row[3] != "untracked" else None
            if not spell or spell["state"] != "now" or spell["before"]:
                continue
            facts = view.ranks.facts(row[0])
            if facts is None:
                continue
            rank, age = facts["last_rank"], spell["months"] - 1
            if (rank_hazard.lookup(self.table, rank, age) is not None) == numbered:
                return row[0], rank, age
        return None

    def test_static_asset_page_reads_the_cell_of_its_rank_today(self):
        asset_id, rank, age = self.ranked_now(True)
        cell = rank_hazard.lookup(self.table, rank, age)
        line = re.search(r'<p class="rank-band" data-isi="rank-band">(.*?)</p>', self.read(f"aset/{asset_id}"), re.S)
        words = text(line.group(1))
        self.assertIn(f"{pages_rankbands.pct(cell['rate'])}% left the ranking within the next 12 months", words)
        self.assertIn(f"(95% interval {pages_rankbands.pct(cell['lo'])}–{pages_rankbands.pct(cell['hi'])}%)", words)
        self.assertIn('href="/jadual-hayat/#rank-bands"', line.group(1))
        ms = text(self.read(f"ms/aset/{asset_id}"))
        self.assertIn("keluar daripada kedudukan dalam 12 bulan berikutnya", ms)

    def add(self, ranks: list[int]) -> tuple[Context, int]:
        """The fixture with one more asset ranked now, with `ranks` from its first ranked month to today."""
        life = copy.deepcopy(self.life)
        last = len(life["dates"]) - 1
        asset_id = max(r[0] for r in life["assets"]) + 1
        first = last - len(ranks) + 1
        life["assets"].append([asset_id, first, last, len(ranks), 0])
        life["ranks"]["rows"].append([asset_id, first, ranks])
        return self.ctx(life), asset_id

    def test_no_sentence_where_the_cell_has_no_number(self):
        # Rank #1-#100 ranked for 48 months or more has too few different assets in the fixture.
        self.assertIsNone(rank_hazard.lookup(self.table, 50, 60))
        ctx, asset_id = self.add([50] * 61)
        card = likethis.card(ctx, asset_id)
        self.assertNotIn('class="rank-band"', card)
        self.assertIn("No rate for this one: fewer than 30 different assets", text(card))
        self.assertNotIn('class="rank-band"', rankchart.section(ctx, asset_id))  # the card holds the sentence now
        if found := self.ranked_now(False):
            self.assertNotIn('class="rank-band"', self.read(f"aset/{found[0]}"))

    def test_band_comes_from_the_rank_today_not_the_highest_rank(self):
        # An asset that entered at #21 and is #369 today, ranked for 40 months: the #101-#500 row, not #1-#100.
        ctx, asset_id = self.add([21] * 40 + [369])
        found = pages_rankbands.found(ctx)
        line = text(likethis.card(ctx, asset_id))
        today = rank_hazard.lookup(found, 369, 40)
        self.assertIsNotNone(today)
        self.assertIn("Of assets ranked #101–#500 that had been ranked for 24–47 months", line)
        self.assertIn(f"{pages_rankbands.pct(today['rate'])}% left the ranking", line)

    def test_age_is_months_since_the_first_ranked_month(self):
        # Ranked in 24 monthly snapshots = 23 months since the first one (12-23 band); 25 snapshots = 24 months.
        for snapshots, words in ((24, "ranked for 12–23 months"), (25, "ranked for 24–47 months")):
            ctx, asset_id = self.add([369] * snapshots)
            line = text(likethis.card(ctx, asset_id))
            self.assertIn(f"Of assets ranked #101–#500 that had been {words}", line)

    def test_row_labels_never_break_inside_a_rank(self):
        for prefix in ("", "ms/"):
            section = re.search(r'id="rank-bands".*?</table>', self.read(f"{prefix}jadual-hayat"), re.S).group(0)
            labels = re.findall(r'<th scope="row">(.*?)</th>', section)
            self.assertEqual(len(labels), len(self.table["rank_bands"]))
            for label in labels:
                outside = re.sub(r'<span class="nobr">#[\d,]+</span>', "", label)
                self.assertNotRegex(outside, r"[#\d]", label)
            self.assertIn('<span class="nobr">#101</span>–<span class="nobr">#500</span>', section)

    def test_the_table_is_computed_once_per_build(self):
        ctx = self.ctx()
        self.assertIs(pages_rankbands.found(ctx), pages_rankbands.found(ctx))

    def test_client_page_gets_the_numbered_cells(self):
        page = self.read("aset")
        data = json.loads(
            re.search(r'<script type="application/json" class="client-data">(.*?)</script>', page, re.S)
            .group(1)
            .replace("<\\/", "</")
        )
        bands = data["bands"]
        numbered = [c for c in self.table["cells"] if c[5] is not None]
        self.assertEqual(len(bands["cells"]), len(numbered))
        c = numbered[0]
        self.assertEqual(bands["cells"][f"{c[0]},{c[1]}"], [*(pages_rankbands.pct(v) for v in c[5:8]), integer(c[4])])
        self.assertEqual((bands["ranks"], bands["ages"]), (self.table["rank_bands"], self.table["age_bands_months"]))
        self.assertEqual(bands["href"], "/jadual-hayat/#rank-bands")
        self.assertIn('data-isi="rank-band"', page)

    def test_no_section_without_monthly_ranks(self):
        life = copy.deepcopy(self.life)
        life.pop("ranks")
        self.assertEqual(pages_rankbands.section(self.ctx(life)), "")
        self.assertIsNone(pages_rankbands.client_data(self.ctx(life)))


if __name__ == "__main__":
    unittest.main()
