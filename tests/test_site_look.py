"""Site look: generated tokens load first, self-hosted fonts, the brand mark and theme switch on every page,
colours only through tokens, and the data colours readable on both theme papers."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config
from aktuari.site import build
from tests.test_site import parse, small

STATIC = build.STATIC
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
COLOUR_FUNCTION = re.compile(r"\b(?:rgba?|hsla?|oklch|lab)\(")
SOURCE_LIMIT = 400


def _luminance(hex_colour: str) -> float:
    value = hex_colour.lstrip("#")
    channels = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    low, high = sorted((_luminance(a), _luminance(b)))
    return (high + 0.05) / (low + 0.05)


def declared(css: str, name: str) -> list[str]:
    """Every literal value given to one custom property, in source order."""
    return re.findall(rf"{re.escape(name)}:\s*(#[0-9a-fA-F]{{6}})", css)


class SiteLookTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, model, cls.out)
        cls.pages = sorted(cls.out.rglob("index.html"))
        cls.codes = config.get(cls.cfg, "site.locales")
        cls.default = config.get(cls.cfg, "site.default_locale")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def home(self, code: str) -> str:
        path = self.out / ("" if code == self.default else code) / "index.html"
        return path.read_text(encoding="utf-8")

    def test_generated_tokens_are_the_first_stylesheet(self):
        self.assertEqual(build.STYLESHEETS[0], "token.css")
        for path in self.pages:
            links = [a["href"] for t, a in parse(path.read_text(encoding="utf-8")).tags if a.get("rel") == "stylesheet"]
            self.assertTrue(links and links[0].startswith("/static/token.css?v="), path)

    def test_every_page_has_the_mark_and_a_labelled_theme_switch(self):
        self.assertTrue(self.pages)
        for path in self.pages:
            tags = parse(path.read_text(encoding="utf-8"))
            switches = tags.having_class("theme")
            self.assertEqual(len(switches), 1, path)
            tag, attrs = switches[0]
            self.assertEqual(tag, "button", path)
            for key in ("aria-label", "data-to-dark", "data-to-light", "data-key"):
                self.assertTrue(attrs.get(key, "").strip(), f"{path}: {key}")
            self.assertTrue(tags.having_class("logo"), path)

    def test_theme_text_comes_from_each_locale(self):
        labels = set()
        for code in self.codes:
            tags = parse(self.home(code))
            attrs = tags.having_class("theme")[0][1]
            labels.add((attrs["data-to-dark"], attrs["data-to-light"]))
        self.assertEqual(len(labels), len(self.codes))

    def test_saved_theme_is_applied_before_first_paint(self):
        head = self.home(self.default).split("</head>")[0]
        self.assertIn(build.THEME_STORAGE_KEY, head)
        self.assertIn("dataset.tema", head)

    def test_tagline_moved_from_the_masthead_to_the_home_page(self):
        for code in self.codes:
            html = self.home(code)
            masthead = html.split('<header class="masthead">')[1].split("</header>")[0]
            self.assertNotIn("tagline", masthead)
            self.assertIn(config.get(self.cfg, "site.tagline")[code].replace("'", "&#x27;"), html)

    def test_fonts_are_self_hosted_and_the_serif_is_gone(self):
        self.assertTrue((STATIC / build.PRELOAD_FONT).is_file())
        fonts = sorted(p.name for p in (STATIC / "fonts").glob("*.woff2"))
        self.assertEqual(fonts, ["figtree-latin.woff2", "geist-mono-latin.woff2"])
        for path in STATIC.glob("*.css"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("Source Serif", text, path.name)
            self.assertNotRegex(text, r"https?://", path.name)

    def test_kit_css_names_no_colour(self):
        text = (STATIC / "kit.css").read_text(encoding="utf-8")
        self.assertEqual(HEX.findall(text), [])
        self.assertIsNone(COLOUR_FUNCTION.search(text))

    def test_base_css_literals_are_only_the_two_data_colours(self):
        for line in (STATIC / "base.css").read_text(encoding="utf-8").splitlines():
            if HEX.search(line) or COLOUR_FUNCTION.search(line):
                self.assertRegex(line.strip(), r"^--(active|inactive): #[0-9a-f]{6};$", line)

    def test_data_colours_read_on_both_papers(self):
        tokens = (STATIC / "token.css").read_text(encoding="utf-8")
        light = re.search(r"--terang-latar:\s*(#[0-9a-fA-F]{6})", tokens).group(1)
        dark = re.search(r"--gelap-latar:\s*(#[0-9a-fA-F]{6})", tokens).group(1)
        base = (STATIC / "base.css").read_text(encoding="utf-8")
        for name in ("--active", "--inactive"):
            values = declared(base, name)
            # one light value, then the dark value under each dark trigger (system preference and the switch)
            self.assertEqual(len(values), 3, name)
            self.assertEqual(values[1], values[2], name)
            self.assertGreaterEqual(contrast(values[0], light), 4.5, f"{name} on light")
            self.assertGreaterEqual(contrast(values[1], dark), 4.5, f"{name} on dark")

    def test_site_sources_stay_small(self):
        sources = [*STATIC.glob("*.css"), *STATIC.glob("*.js"), *(build.HERE / "templates").glob("*.html")]
        for path in sources:
            lines = path.read_text(encoding="utf-8").count("\n")
            self.assertLessEqual(lines, SOURCE_LIMIT, path.name)


if __name__ == "__main__":
    unittest.main()
