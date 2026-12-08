"""The "Coins like this one" card (ADR 0041): the cell of the asset's rank and age today with its 95% interval and
how many different assets it holds, two references on one scale, the sentence that it is a base rate and not a
forecast, the reason when there is no rate, its place first on asset pages and in the home hero, the client page's
empty card, and no safe/risky/buy/sell wording in either language. Built from the synthetic fixtures."""

from __future__ import annotations

import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config, i18n, rank_hazard
from aktuari.site import build, likethis, pages_lifetable, pages_rankbands
from aktuari.site.context import Context
from aktuari.site.fmt import Text, integer
from tests.test_site import small, small_catalogue
from tests.test_site_lifetable import load_life, text

ADVICE = {"en": r"\b(safe|safer|risky|risk|buy|sell)\b", "ms": r"\b(selamat|berisiko|risiko|beli|jual)\b"}


class Card(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.life = load_life(cls.cfg)
        cls.catalogue = small_catalogue(cls.cfg)
        cls.table = rank_hazard.compute(cls.life, cls.cfg)
        cls.view = pages_lifetable.Life(cls.life, cls.cfg)
        cls.paged = [r for r in cls.catalogue["rows"] if r[3] in config.get(cls.cfg, "assets.page_statuses")]
        cls.example = cls.ranked(numbered=True)
        cls.cfg["home"]["example_id"] = cls.example
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out, assets_document=cls.catalogue, life_document=cls.life)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def ranked(cls, numbered: bool) -> int | None:
        """A catalogue asset with a static page, ranked today, whose cell has (or has not) a number."""
        for row in cls.paged:
            spell = cls.view.spell(row[0])
            if not spell or spell["state"] != "now" or spell["before"]:
                continue
            facts = cls.view.ranks.facts(row[0])
            if (
                facts
                and (rank_hazard.lookup(cls.table, facts["last_rank"], spell["months"] - 1) is not None) == numbered
            ):
                return row[0]
        return None

    def read(self, path: str) -> str:
        return (self.out / path / "index.html").read_text("utf-8")

    def ctx(self, life: dict | None = None, code: str = "en") -> Context:
        view = pages_lifetable.Life(life or self.life, self.cfg)
        return Context(Text(code, i18n.load(code)), self.cfg, self.model, config.ROOT, (), life=view)

    def add(self, ranks: list[int]) -> tuple[Context, int]:
        """The fixture with one more asset ranked now, `ranks` from its first ranked month to today."""
        life = copy.deepcopy(self.life)
        last = len(life["dates"]) - 1
        asset_id = max(r[0] for r in life["assets"]) + 1
        life["assets"].append([asset_id, last - len(ranks) + 1, last, len(ranks), 0])
        life["ranks"]["rows"].append([asset_id, last - len(ranks) + 1, ranks])
        return self.ctx(life), asset_id

    def test_ranked_asset_gets_its_cell_with_n_interval_and_the_base_rate_sentence(self):
        spell = self.view.spell(self.example)
        facts = self.view.ranks.facts(self.example)
        cell = rank_hazard.lookup(self.table, facts["last_rank"], spell["months"] - 1)
        words = text(likethis.card(self.ctx(), self.example))
        rate = pages_rankbands.pct(cell["rate"])
        self.assertIn(f"{rate}% of coins at this rank and age left the ranking within 12 months", words)
        self.assertIn(f"({integer(cell['assets'])} different assets)", words)
        lo, hi = pages_rankbands.pct(cell["lo"]), pages_rankbands.pct(cell["hi"])
        self.assertIn(f"(95% interval {lo}–{hi}%)", words)
        self.assertIn("A base rate from past rankings, not a forecast.", words)

    def test_references_are_on_one_scale_and_the_top_band_compares_with_the_lowest(self):
        # #50 for 30 months: the #1-#100 row, so the band reference is the last (open) band at the same age.
        ctx, asset_id = self.add([50] * 31)
        card = likethis.card(ctx, asset_id)
        labels = [text(x).strip() for x in re.findall(r'<span class="like-label">(.*?)</span>', card)]
        self.assertEqual(labels[0], "Its rank and age: #1–#100, 24–47 months")
        lowest = pages_rankbands.rank_words(ctx, self.table, len(self.table["rank_bands"]) - 1)
        self.assertIn(f"{lowest}, same age", labels)
        self.assertEqual(labels[-1], "Any rank, ranked 30 months or more")
        widths = [float(w) for w in re.findall(r'style="width:([\d.]+)%"', card)]
        self.assertEqual(len(widths), len(labels))
        self.assertAlmostEqual(max(widths), 100.0)
        # The age-only bar prints the number the rank section prints.
        chance = ctx.life.ranks.chances[31][0]
        self.assertIn(f'<span class="like-value">{chance * 100:.0f}%</span></li></ul>', card)

    def test_a_lower_band_compares_with_the_top_100(self):
        ctx, asset_id = self.add([369] * 31)
        labels = re.findall(r'<span class="like-label">(.*?)</span>', likethis.card(ctx, asset_id))
        self.assertIn("#1–#100, same age", [text(x).strip() for x in labels])

    def test_no_rate_says_why(self):
        life = copy.deepcopy(self.life)
        ctx = self.ctx(life)
        never = max(r[0] for r in life["assets"]) + 1000
        self.assertIn("No rate for this one: it has not held a monthly rank since", text(likethis.card(ctx, never)))
        gone = next(r[0] for r in life["assets"] if r[2] < len(life["dates"]) - 3)
        words = text(likethis.card(ctx, gone))
        self.assertIn("it is not in the latest monthly ranking", words)
        self.assertIn("Last ranked #", words)
        before = next((r[0] for r in life["assets"] if r[1] == 0 and r[2] == len(life["dates"]) - 1), None)
        if before is not None and ctx.life.ranks.facts(before):
            self.assertIn("so how long it has been ranked is not known", text(likethis.card(ctx, before)))
        card = likethis.card(ctx, never, year_line="Added that year: 3 of 9 active.")
        self.assertIn('<p class="like-year">Added that year: 3 of 9 active.</p>', card)
        self.assertIn("not a forecast", card)

    def test_card_is_the_first_block_after_the_title_on_asset_pages(self):
        for prefix in ("", "ms/"):
            page = self.read(f"{prefix}aset/{self.example}")
            self.assertEqual(page.count('id="coins-like-this"'), 1)
            at = page.index('id="coins-like-this"')
            self.assertLess(page.index('id="a-title"'), at)
            for later in ('id="a-life"', 'id="a-rank"', 'id="a-year"'):
                self.assertLess(at, page.index(later), later)
        self.assertIn("bukan ramalan", self.read(f"ms/aset/{self.example}"))

    def test_home_hero_holds_the_example_asset_card(self):
        page = self.read("")
        hero = page[page.index('<section class="hero"') : page.index('<figure class="census"')]
        self.assertIn('id="coins-like-this"', hero)
        self.assertIn(
            f'href="/aset/{self.example}/"', re.search(r'<h2 id="coins-like-this-h">(.*?)</h2>', hero).group(1)
        )
        cfg = copy.deepcopy(self.cfg)
        cfg["home"]["example_id"] = 999_999_999
        ctx = Context(Text("en", i18n.load("en")), cfg, self.model, config.ROOT, (), life=self.view)
        self.assertEqual(likethis.home_card(ctx), "")  # an id missing from the catalogue: no card

    def test_home_card_is_compact_and_the_asset_page_card_is_whole(self):
        # R7: the hero card drops the rank sentence and the bar note so it fits the first screen; the asset page
        # its title links to keeps both, and both still say "not a forecast".
        bars_note = Text("en", i18n.load("en")).raw("like.bars_note")
        page = self.read("")
        hero = page[page.index('<section class="hero"') : page.index('<figure class="census"')]
        asset = self.read(f"aset/{self.example}")
        self.assertNotIn('class="rank-band"', hero)
        self.assertNotIn(bars_note, hero)
        self.assertIn('class="rank-band"', asset)
        self.assertIn(bars_note, asset)
        for html in (hero, asset):
            self.assertIn("not a forecast", html)
            self.assertIn('class="like-bars"', html)
        self.assertLess(hero.index('id="h-title"'), hero.index('class="hero-text"'))  # the headline spans the hero

    def test_client_page_has_the_empty_card_and_its_sentences(self):
        page = self.read("aset")
        self.assertIn('<section class="like" id="coins-like-this" aria-labelledby="coins-like-this-h" hidden>', page)
        data = json.loads(
            re.search(r'<script type="application/json" class="client-data">(.*?)</script>', page, re.S)
            .group(1)
            .replace("<\\/", "</")
        )
        self.assertEqual(data["like"]["latest"], self.life["dates"][-1])
        self.assertIn("{min}", data["like"]["text"]["none_few"])
        self.assertLess(page.index('id="coins-like-this"'), page.index('data-isi="year"'))

    def test_no_safety_or_trading_words_in_either_language(self):
        for code in ("en", "ms"):
            block = " ".join(v for k, v in i18n.load(code).items() if k.startswith("like."))
            self.assertNotRegex(block.lower(), ADVICE[code])
            ctx = self.ctx(code=code)
            for asset_id in (self.example, max(r[0] for r in self.life["assets"]) + 1000):
                self.assertNotRegex(text(likethis.card(ctx, asset_id)).lower(), ADVICE[code])


if __name__ == "__main__":
    unittest.main()
