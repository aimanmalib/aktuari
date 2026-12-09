"""The list check at /semak/ (ADR 0048): the page in both languages with its form, empty table and setup for
portfolio.js; the home hero link; no page and no link without the life table; the words carry no safe/risky/buy/sell
wording; and the script's `pick` (between the `portfolio-pick:begin/end` markers) chooses, run under Node on the
frozen rows of tests.test_search_order, the asset the search lists first for an exact symbol or name."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from aktuari import config, i18n
from aktuari.site import build, pages_portfolio
from tests.test_likethis import ADVICE
from tests.test_search_order import ROWS
from tests.test_site import small, small_catalogue
from tests.test_site_lifetable import load_life

SCRIPT = Path(__file__).resolve().parents[1] / "aktuari" / "site" / "static" / "portfolio.js"


def setup_data(html: str) -> dict:
    found = re.search(r'<script type="application/json" class="portfolio-data">(.*?)</script>', html, re.S)
    return json.loads(found.group(1))


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.catalogue = small_catalogue(cls.cfg)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out, assets_document=cls.catalogue, life_document=load_life(cls.cfg))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, path: str) -> str:
        return (self.out / path / "index.html").read_text("utf-8")

    def test_page_in_both_languages(self):
        for path, code in (("semak", "en"), ("ms/semak", "ms")):
            with self.subTest(path=path):
                html = self.read(path)
                words = i18n.load(code)
                self.assertIn('id="portfolio"', html)
                self.assertIn('<textarea id="pf-q" name="q"', html)
                self.assertIn(words["portfolio.title"], html)
                self.assertRegex(html, r'<script src="/static/portfolio\.js\?v=\w+" defer>')
                self.assertIn('href="/static/portfolio.css?v=', html)
                data = setup_data(html)
                self.assertEqual(data["max"], config.get(self.cfg, "portfolio.max_items"))
                self.assertEqual(set(data["text"]), set(pages_portfolio.SCRIPT_TEXT))
                self.assertTrue(data["index"].startswith("/" + config.get(self.cfg, "search.index_dir") + "/"))
                self.assertIn("{bucket}", data["ids"])

    def test_example_list_from_config(self):
        example = config.get(self.cfg, "portfolio.example")
        self.assertLessEqual(len(example), config.get(self.cfg, "portfolio.max_items"))
        self.assertIn("?q=" + "+".join(example), self.read("semak"))

    def test_search_index_carries_the_rank_fields(self):
        """The script reads fields 6-8 (rank, month, rate) of the index rows it matches."""
        shard = json.loads((self.out / config.get(self.cfg, "search.index_dir") / "a.json").read_text("utf-8"))
        self.assertTrue(shard["rows"])
        self.assertTrue(all(len(row) == 9 for row in shard["rows"]))

    def test_home_links_here(self):
        self.assertIn('<p class="pf-link"><a href="/semak/">', self.read(""))
        self.assertIn('<p class="pf-link"><a href="/ms/semak/">', self.read("ms"))

    def test_no_advice_words(self):
        for code, pattern in ADVICE.items():
            words = i18n.load(code)
            text = " ".join(v for k, v in words.items() if k.startswith("portfolio.") or k == "home.portfolio_link")
            with self.subTest(code=code):
                self.assertIsNone(re.search(pattern, text, re.I))


class WithoutLifeTable(unittest.TestCase):
    def test_no_page_and_no_link(self):
        cfg = config.load()
        cfg["life_table"]["enabled"] = False
        model = small(build.load_model(config.ROOT / config.get(cfg, "paths.fixture_model")))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            build.build(cfg, model, out, assets_document=small_catalogue(cfg), life_document=load_life(cfg))
            self.assertFalse((out / "semak").exists())
            self.assertNotIn("pf-link", (out / "index.html").read_text("utf-8"))


def pick_source() -> str:
    text = SCRIPT.read_text(encoding="utf-8")
    start, end = text.index("portfolio-pick:begin"), text.index("portfolio-pick:end")
    return text[text.index("\n", start) + 1 : text.rindex("\n", 0, end)]


def run_pick(token: str, extra: list | None = None) -> dict:
    rows = [row + [""] for row in ROWS + (extra or [])]  # the rate field the index adds after the ranked month
    script = (
        pick_source()
        + f"\nvar found = pick({json.dumps(rows)}, {json.dumps(token)});\n"
        + "process.stdout.write(JSON.stringify({id: found.row && found.row[0], others: found.others}));\n"
    )
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=60, check=True)
    return json.loads(done.stdout)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Pick(unittest.TestCase):
    def test_symbol_picks_the_asset_the_search_lists_first(self):
        for token, wanted, others in (("PEPE", 24478, 5), ("sol", 5426, 2), ("Trump", 35336, 2), ("luna", 20314, 2)):
            with self.subTest(token=token):
                self.assertEqual(run_pick(token), {"id": wanted, "others": others})

    def test_active_comes_before_a_better_ranked_untracked_or_inactive(self):
        # ADR 0048 rule 2: status first, rank second. These fixtures out-rank Pepe (#43) but are not active.
        for status in ("untracked", "inactive"):
            with self.subTest(status=status):
                extra = [[99001, "PEPE", "Ranked Pepe", status, "2025-01-01", "eth", 10, "2026-12"]]
                self.assertEqual(run_pick("PEPE", extra), {"id": 24478, "others": 6})

    def test_exact_name_when_no_symbol_matches(self):
        self.assertEqual(run_pick("Terra Classic"), {"id": 4172, "others": 0})
        self.assertEqual(run_pick("solana"), {"id": 5426, "others": 0})

    def test_prefix_is_not_a_match(self):
        self.assertEqual(run_pick("pep"), {"id": None, "others": 0})


def bar_width(rate) -> str:
    text = SCRIPT.read_text(encoding="utf-8")
    start, end = text.index("portfolio-bar:begin"), text.index("portfolio-bar:end")
    source = text[text.index("\n", start) + 1 : text.rindex("\n", 0, end)]
    script = source + f"\nprocess.stdout.write(barWidth({json.dumps(rate)}));\n"
    return subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=60, check=True).stdout


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Bar(unittest.TestCase):
    def test_bar_width_is_absolute(self):
        """ADR 0050: the rate is the width on a 0-100 % track, not a share of the highest rate in the list."""
        for rate, width in (("9.6", "9.6%"), ("1.0", "1.5%"), ("39.0", "39.0%"), ("120", "100.0%"), ("", "0%")):
            with self.subTest(rate=rate):
                self.assertEqual(bar_width(rate), width)
