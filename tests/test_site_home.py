"""Home page: the product in a browser and a phone frame (light and dark shots with fixed sizes), at least six
sections, the latest-snapshot block and its summary file, questions in every locale, the demo commands and video,
and the design bans (no blur, no glass, no small-caps labels, no colour literals in the new sheets)."""

from __future__ import annotations

import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config, i18n
from aktuari.site import build, pages_home
from tests.test_site import small, small_catalogue
from tests.test_site_look import COLOUR_FUNCTION, HEX

STATES = ("muat", "ada", "kosong", "ralat")


def _build(cfg: dict, model: dict, out: Path, catalogue: dict | None = None) -> None:
    build.build(cfg, model, out, assets_document=catalogue)


class HomePageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        _build(cls.cfg, cls.model, cls.out, small_catalogue(cls.cfg))
        cls.codes = config.get(cls.cfg, "site.locales")
        default = config.get(cls.cfg, "site.default_locale")
        cls.homes = {c: (cls.out / ("" if c == default else c) / "index.html").read_text("utf-8") for c in cls.codes}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_two_device_frames_each_with_a_light_and_a_dark_shot(self):
        shots = config.get(self.cfg, "site.shots")
        folder = build.STATIC.parent / shots["dir"]
        for code, html in self.homes.items():
            self.assertEqual(html.count('<figure class="browser">'), 1, code)
            self.assertEqual(html.count('<figure class="phone">'), 1, code)
            images = re.findall(
                r'<img class="shot shot-(light|dark)" src="/([^"?]+)\?v=\w+" width="(\d+)" '
                r'height="(\d+)" alt="([^"]+)"',
                html,
            )
            self.assertEqual(sorted(i[0] for i in images), ["dark", "dark", "light", "light"], code)
            for _theme, src, width, height, _alt in images:
                path = build.STATIC.parent / src
                self.assertEqual(path.parent, folder)
                self.assertEqual(pages_home.webp_size(path), (int(width), int(height)))
                self.assertLessEqual(path.stat().st_size, shots["max_kb"] * 1024, src)
            self.assertIn(config.get(self.cfg, "site.shots.browser.path"), html)

    def test_at_least_six_sections_with_headings(self):
        for code, html in self.homes.items():
            self.assertEqual(html.count("<h1"), 1, code)
            self.assertGreaterEqual(html.count("<h2"), 6, code)

    def test_questions_come_from_config_and_every_locale(self):
        ids = config.get(self.cfg, "site.faq")
        self.assertGreaterEqual(len(ids), 5)
        for code in self.codes:
            strings = i18n.load(code)
            for key in ids:
                self.assertTrue(strings[f"home.faq.q_{key}"].strip(), f"{code} {key}")
                self.assertTrue(strings[f"home.faq.a_{key}"].strip(), f"{code} {key}")
            html = self.homes[code]
            self.assertEqual(html.count("<details><summary>"), len(ids), code)
            self.assertNotRegex(html, r"\{\w+\}", f"{code}: a placeholder was left unfilled")

    def test_latest_snapshot_block_and_its_summary_file(self):
        summary = json.loads((self.out / "data" / pages_home.SUMMARY).read_text("utf-8"))
        self.assertEqual(set(summary), {"snapshot", "counts"})
        self.assertEqual(summary["counts"]["inactive"], self.model["counts"]["by_status"]["inactive"])
        for code, html in self.homes.items():
            self.assertIn(f'data-hidup="/data/{pages_home.SUMMARY}"', html, code)
            for state in STATES:
                self.assertEqual(html.count(f'data-keadaan="{state}"'), 1, f"{code} {state}")
            for status in ("active", "inactive", "untracked"):
                self.assertRegex(html, rf'<a data-medan="counts\.{status}" class="num" href="[^"]+">[\d,]+</a>')

    def test_demo_lists_the_commands_and_shows_a_video_only_when_set(self):
        for command in config.get(self.cfg, "site.demo_commands"):
            self.assertIn(command.replace("&", "&amp;"), self.homes["en"])
        self.assertEqual(config.get(self.cfg, "site.video_url"), "")
        self.assertNotIn("<video", self.homes["en"])
        cfg = copy.deepcopy(self.cfg)
        cfg["site"]["video_url"] = "https://example.org/demo.mp4"
        with tempfile.TemporaryDirectory() as tmp:
            _build(cfg, self.model, Path(tmp) / "site")
            self.assertIn('<video class="video" controls', (Path(tmp) / "site" / "index.html").read_text("utf-8"))

    def test_language_redirect_keeps_the_query(self):
        # /ms/?keadaan=ralat for a reader who chose English must land on /?keadaan=ralat, not on a bare /.
        for code, html in self.homes.items():
            self.assertIn("location.replace(a[l]+location.search+location.hash)", html, code)

    def test_census_squares_match_the_headline_share(self):
        share = self.model["share"]["overall"]["share"]
        html = self.homes["en"]
        self.assertEqual(html.count('<i class="x" style="--i:'), round(share * pages_home.CENSUS_CELLS))
        field = re.search(r'<div class="census-field"[^>]*>(.*?)</div>', html).group(1)
        self.assertEqual(field.count("<i"), pages_home.CENSUS_CELLS)

    def test_design_bans_hold_in_every_stylesheet(self):
        for name in build.STYLESHEETS:
            css = (build.STATIC / name).read_text("utf-8")
            for banned in ("backdrop-filter", "filter: blur", "all-small-caps", "text-transform: uppercase"):
                self.assertNotIn(banned, css, f"{name}: {banned}")
        for name in ("home.css", "bands.css"):
            css = (build.STATIC / name).read_text("utf-8")
            self.assertEqual(HEX.findall(css) + COLOUR_FUNCTION.findall(css), [], name)

    def test_config_rejects_a_bad_home_list(self):
        for dotted, value in (
            ("faq", []),
            ("faq", ["a", "a"]),
            ("video_url", "http://example.org/v.mp4"),
            ("demo_commands", []),
        ):
            cfg = copy.deepcopy(self.cfg)
            cfg["site"][dotted] = value
            self.assertTrue(config.validate(cfg), f"{dotted}={value!r} accepted")
        cfg = copy.deepcopy(self.cfg)
        cfg["site"]["shots"]["browser"]["viewport"] = [1440]
        self.assertTrue(config.validate(cfg))
        self.assertEqual(config.validate(self.cfg), [])


if __name__ == "__main__":
    unittest.main()
