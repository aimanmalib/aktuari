"""Pages for findings within one year added and shared symbols (ADR 0029), built from the fixture model with one
year finding added (the synthetic catalogue is too small for any group of 500)."""

from __future__ import annotations

import html as html_mod
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config
from aktuari.site import build
from tests.test_site import small, small_catalogue

FINDING = {
    "id": "2022-chain-sample-a-vs-native",
    "year": 2022,
    "dimension": "chain",
    "groups": [
        {
            "key": "sample-a",
            "label": "Sample A",
            "n": 1189,
            "active": 169,
            "share": 0.142136,
            "lower": 0.123439,
            "upper": 0.163138,
        },
        {
            "key": "native",
            "label": None,
            "n": 505,
            "active": 20,
            "share": 0.039604,
            "lower": 0.025782,
            "upper": 0.060378,
        },
    ],
    "diff_points": 10.25,
    "test": {"method": "two-proportion", "statistic": 37.59323, "df": 1, "p": 8.715e-10},
}


def text(html: str) -> str:
    return re.sub(r"\s+", " ", html_mod.unescape(re.sub(r"<[^>]+>", "", html)))


class YearFindingPagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.model["year_findings"]["findings"] = [FINDING]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out, assets_document=small_catalogue(cls.cfg))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, path: str) -> str:
        return (self.out / path / "index.html").read_text("utf-8")

    def test_home_section_titles_state_the_findings(self):
        home = self.read("")
        heading = text(re.search(r'<h2 id="h-findings">(.*?)</h2>', home, re.S).group(1))
        self.assertEqual(
            heading, "Sample A 14.2% against No token platform 4.0%: active today, of the assets added in 2022"
        )
        census = text(re.search(r'<h2 id="h-census">(.*?)</h2>', home, re.S).group(1))
        self.assertRegex(census, r"^(Every year from \d{4} to \d{4}, fewer than 20% of|By the year)")
        label = text(re.search(r'<h2 id="h-chart">(.*?)</h2>', home, re.S).group(1))
        self.assertRegex(label, r"^Inactive is a label CoinMarketCap used before 2019: [\d,]+ of the [\d,]+ inactive")
        symbols = self.model["symbols"]
        band = text(re.search(r'<h2 id="h-symbols">(.*?)</h2>', home, re.S).group(1))
        self.assertIn(f"{symbols['assets_sharing']:,} of the {symbols['assets']:,} listed assets", band)
        # Findings come before the inactive-share chart, which now sits under its label heading.
        self.assertLess(home.index('id="h-findings"'), home.index('id="h-chart"'))

    def test_card_titles_do_not_nest_links(self):
        for path in ("", "dapatan"):
            for card in re.findall(r'<li class="card"[^>]*>(.*?)</li>', self.read(path), re.S):
                title = re.match(r"<a [^>]*>(.*?)</a>", card, re.S).group(1)
                self.assertNotIn("<a", title, path)

    def test_findings_page_lists_year_findings_then_the_label_section(self):
        page = self.read("dapatan")
        self.assertIn(f'id="y-{FINDING["id"]}"', page)
        plain = text(page)
        self.assertIn("Sample A: 169 of 1,189 active (14.2%, 95% CI 12.3–16.3%)", plain)
        self.assertIn("χ² 37.59, p < 0.0001", plain)
        self.assertLess(page.index('id="f-list"'), page.index('id="f-label"'))
        self.assertIn("Inactive is a label CoinMarketCap used before 2019", plain)

    def test_symbols_page_and_method_text(self):
        symbols = self.model["symbols"]
        for prefix in ("", "ms/"):
            page = self.read(f"{prefix}simbol")
            h1 = text(re.search(r'<h1 id="s-title">(.*?)</h1>', page, re.S).group(1))
            self.assertIn(f"{symbols['assets_sharing']:,}", h1)
            self.assertIn(f"{symbols['assets']:,}", h1)
            self.assertIn(f"?q={symbols['top'][0]['symbol']}", page)
        method = text(self.read("kaedah"))
        self.assertNotIn("no lifetime to draw", method)
        self.assertIn("Derivatives listings", method)
        self.assertNotIn("tiada jangka hayat untuk dilukis", text(self.read("ms/kaedah")))

    def test_asset_page_says_how_many_assets_share_its_symbol(self):
        first = sorted((self.out / "aset").glob("*/index.html"))[0]
        page = text(first.read_text("utf-8"))
        self.assertRegex(
            page, r"(\d+ other listed assets use the symbol \S+, \d+ of them active|No other listed asset)"
        )


if __name__ == "__main__":
    unittest.main()


def life_pair(year: str, s_eth: float, s_bnb: float) -> dict:
    side = {"lo": 0.0, "hi": 1.0, "n": 600}
    return {
        "year": year,
        "months": 24,
        "a": {**side, "group": "ethereum", "s": s_eth},
        "b": {**side, "group": "bnb", "s": s_bnb},
        "p": 1e-9,
        "gap_points": round((s_eth - s_bnb) * 100, 2),
        "intervals_apart": True,
        "finding": True,
    }


class FindingsOrderTest(unittest.TestCase):
    """ADR 0037: life-table chain findings and the fate finding lead; tag pairs sit under the tag coverage table."""

    @classmethod
    def setUpClass(cls):
        from tests.test_site_lifetable import load_life

        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        tag = {**FINDING, "id": "2025-tag-sample-tag-vs-memes", "year": 2025, "dimension": "tag"}
        cls.model["year_findings"]["findings"] = [FINDING, tag]
        life = load_life(cls.cfg)
        life["chains"]["findings"] = [life_pair("2021", 0.473, 0.278), life_pair("2022", 0.41, 0.228)]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out, assets_document=small_catalogue(cls.cfg), life_document=life)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, path: str) -> str:
        return (self.out / path / "index.html").read_text("utf-8")

    def test_findings_page_order_and_tag_coverage(self):
        for prefix in ("", "ms/"):
            page = self.read(f"{prefix}dapatan")
            spots = [page.index(f'id="{anchor}"') for anchor in ("f-life", "f-list", "f-tags", "f-label")]
            self.assertEqual(spots, sorted(spots), prefix)
            life, chains = page[spots[0] : spots[1]], page[spots[1] : spots[2]]
            tags = page[spots[2] : spots[3]]
            self.assertIn("473", life)
            self.assertIn("#fate-finding", life)  # the fate card sits with the life-table findings
            self.assertIn(f'id="y-{FINDING["id"]}"', chains)
            self.assertNotIn("y-2025-tag-", chains)
            self.assertIn('id="y-2025-tag-sample-tag-vs-memes"', tags)
            coverage = self.model["year_findings"]["tag_coverage"]["statuses"]["active"]
            self.assertIn(f">{coverage['n']:,}<", tags)
        plain = text(self.read("dapatan"))
        self.assertIn("Tags mostly mark tracked assets", plain)
        self.assertIn("Tag kebanyakannya menanda aset yang dijejak", text(self.read("ms/dapatan")))

    def test_home_leads_with_the_life_table_finding_without_repeating_it(self):
        home = self.read("")
        heading = text(re.search(r'<h2 id="h-findings">(.*?)</h2>', home, re.S).group(1))
        self.assertRegex(heading, r" 473 against .* 278 per 1,000 still ranked 2 years after entering in 2021$")
        band = home[home.index('id="h-findings"') : home.index("</section>", home.index('id="h-findings"'))]
        titles = [text(t) for t in re.findall(r'<li class="card"[^>]*><a [^>]*>(.*?)</a>', band, re.S)]
        self.assertEqual(len(titles), 2, titles)
        self.assertRegex(titles[0], r" 410 against .* 228 per 1,000", titles)
        self.assertTrue(titles[1].startswith("The top 100 of"), titles)
