"""The home page in plain words: the question names the reader and labels the search, which sits right under the
headline; two life-table findings in sentences with numbers read from the model; finding cards on the home page
without the test statistics; the glossary on the method page in every locale; the two compared entry years drawn
strong and named in the chart. Built from the synthetic fixtures."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config, i18n
from aktuari.site import build, lifechart, pages_lifetable
from aktuari.site.fmt import integer
from tests.test_site import small, small_catalogue
from tests.test_site_lifetable import load_life, text
from tests.test_site_year_findings import FINDING


class PlainHome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.life = load_life(cls.cfg)
        model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        model["year_findings"]["findings"] = [FINDING]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, model, cls.out, assets_document=small_catalogue(cls.cfg), life_document=cls.life)
        cls.codes = config.get(cls.cfg, "site.locales")
        cls.default = config.get(cls.cfg, "site.default_locale")
        cls.words = {c: i18n.load(c) for c in cls.codes}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def page(self, code: str, path: str = "") -> str:
        prefix = "" if code == self.default else code
        return (self.out / prefix / path / "index.html").read_text("utf-8")

    def hero(self, code: str) -> str:
        return re.search(r'<section class="hero".*?</section>', self.page(code), re.S).group(0)

    def test_the_question_labels_the_search_right_under_the_headline(self):
        for code in self.codes:
            hero = self.hero(code)
            question = re.escape(self.words[code]["home.question"].replace("'", "&#x27;"))
            self.assertRegex(hero, rf"<label for=\"q-home\">{question}</label>", code)
            # Headline, then the search, then the tagline: the search is the second thing read.
            self.assertLess(hero.index("</h1>"), hero.index('class="finder"'), code)
            self.assertLess(hero.index('class="finder"'), hero.index('class="tagline"'), code)

    def test_two_findings_in_words_with_numbers_from_the_model(self):
        rule = config.get(self.cfg, "life_table.home_points")
        view = pages_lifetable.Life(self.life, self.cfg)
        recent = view.cohort_at(rule["recent"], rule["months"])
        early = view.cohort_at(rule["early"], rule["months"])
        status = self.life["status"]
        gone = status["inactive"]["ever"] + status["untracked"]["ever"]
        for code in self.codes:
            points = re.search(r'<ul class="life-points">(.*?)</ul>', self.page(code), re.S).group(1)
            items = re.findall(r"<li>(.*?)</li>", points, re.S)
            self.assertEqual(len(items), 2, code)
            first, second = (text(i) for i in items)
            self.assertIn(rule["recent"], first)
            self.assertIn(rule["early"], first)
            self.assertIn(integer(recent), first)
            self.assertIn(integer(early), first)
            for n in (gone, status["untracked"]["ever"], status["inactive"]["ever"]):
                self.assertIn(integer(n), second, code)
            # Every number links to the ranking calls on the receipts page.
            self.assertEqual(points.count('href="'), 5, code)

    def test_faster_or_slower_follows_the_numbers(self):
        rule = config.get(self.cfg, "life_table.home_points")
        view = pages_lifetable.Life(self.life, self.cfg)
        faster = view.cohort_at(rule["recent"], rule["months"]) < view.cohort_at(rule["early"], rule["months"])
        key = "point_faster" if faster else "point_slower"
        lead = self.words["en"][f"life.{key}"].split("{recent}")[1].split(":")[0]
        self.assertIn(lead, text(self.page("en")))

    def test_home_finding_cards_leave_the_test_to_the_findings_page(self):
        for code in self.codes:
            cards = re.search(r'<ol class="cards">(.*?)</ol>', self.page(code), re.S).group(1)
            self.assertIn(f'id="y-{FINDING["id"]}"', cards, code)
            self.assertNotIn("χ²", cards, code)
            self.assertNotIn("CI", text(cards), code)
        self.assertIn("χ²", self.page("en", "dapatan"))

    def test_the_glossary_on_the_method_page_in_every_locale(self):
        keys = config.get(self.cfg, "site.glossary")
        self.assertGreaterEqual(len(keys), 5)
        for code in self.codes:
            method = self.page(code, "kaedah")
            section = re.search(r'<section id="m-words".*?</section>', method, re.S).group(0)
            self.assertEqual(section.count("<dt>"), len(keys), code)
            for key in keys:
                self.assertIn(self.words[code][f"glossary.{key}_term"], text(section), code)
            self.assertIn("#m-words", self.hero(code), code)

    def test_home_and_asset_words_drop_the_old_jargon(self):
        home = text(self.page("en"))
        for word in ("inactive share", "left out of every share", "untracked, not counted", "χ²"):
            self.assertNotIn(word, home)
        asset = next((self.out / "aset").glob("*/index.html")).read_text("utf-8")
        for word in ("left out of every share", "Inactive share", "untracked, not counted"):
            self.assertNotIn(word, asset)


class MarkedYears(unittest.TestCase):
    def test_marked_years_are_drawn_last_and_named_at_the_line_end(self):
        cfg = config.load()
        life = load_life(cfg)
        words = {k: k for k in ("title", "desc", "axis_x", "axis_y", "all", "year", "marker", "years")}
        for kind in lifechart.SHAPES:
            svg = lifechart.render(life, kind, words, "c", 24, ("2023", "2018"))
            marks = re.findall(r'<g class="life-year life-mark">.*?</g>', svg, re.S)
            self.assertEqual(len(marks), 2, kind)
            self.assertEqual(sorted(re.findall(r'class="life-end"[^>]*>(\d{4})<', svg)), ["2018", "2023"])
            self.assertGreater(svg.index("life-mark"), svg.rindex('<g class="life-year">'), kind)
            plain = lifechart.render(life, kind, words, "c", 24)
            self.assertNotIn("life-mark", plain)


if __name__ == "__main__":
    unittest.main()
