"""Static site: every page in every locale, numbers linked to their source (PRD H6), safe output folder."""

from __future__ import annotations

import copy
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stderr
from html.parser import HTMLParser
from pathlib import Path

from aktuari import cli, config
from aktuari.site import build, chart, fmt, pages


class Collector(HTMLParser):
    """Tags with their attributes, in document order."""

    def __init__(self):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def having_class(self, name: str) -> list[tuple[str, dict]]:
        return [(t, a) for t, a in self.tags if name in (a.get("class") or "").split()]


def parse(text: str) -> Collector:
    collector = Collector()
    collector.feed(text)
    return collector


class SiteBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.model = build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model"))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        cls.written = build.build(cls.cfg, cls.model, cls.out)
        cls.codes = config.get(cls.cfg, "site.locales")
        cls.default = config.get(cls.cfg, "site.default_locale")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def page(self, code: str, key: str) -> str:
        prefix = "" if code == self.default else f"{code}/"
        return (self.out / prefix / pages.PATHS[key] / "index.html").read_text(encoding="utf-8")

    def test_every_page_in_every_locale(self):
        self.assertEqual(len(self.written), len(self.codes) * len(pages.PAGES))
        for code in self.codes:
            for key in pages.PAGES:
                text = self.page(code, key)
                self.assertIn(f'<html lang="{code}">', text)
                # The chart readout template (JSON for the script) keeps its placeholders on purpose.
                visible = re.sub(r'<script type="application/json".*?</script>', "", text, flags=re.S)
                found = re.search(r"\{[a-z_]+\}", visible)
                self.assertIsNone(found, f"unfilled placeholder in {code}/{key}")

    def test_numbers_link_to_their_source(self):
        for code in self.codes:
            receipts = pages.Context(fmt.Text(code, {}), self.cfg, self.model, config.ROOT, ()).href(
                "receipts", anchor=pages.DATA_ANCHOR
            )
            for key in ("home", "method"):
                nums = parse(self.page(code, key)).having_class("num")
                self.assertTrue(nums, f"no published numbers on {code}/{key}")
                for tag, attrs in nums:
                    self.assertEqual((tag, attrs.get("href")), ("a", receipts))
        en = [len(parse(self.page(self.default, k)).having_class("num")) for k in pages.PAGES]
        for code in self.codes:
            self.assertEqual([len(parse(self.page(code, k)).having_class("num")) for k in pages.PAGES], en)

    def test_receipts_page_lists_every_call_and_the_data_source(self):
        text = self.page(self.default, "receipts")
        rows = re.findall(r'<tr id="r-[0-9a-f]{12}">', text)
        self.assertEqual(len(rows), len(self.model["receipts"]))
        self.assertIn(f'id="{pages.DATA_ANCHOR}"', text)
        self.assertNotIn(config.get(self.cfg, "api.key_header"), text)

    def test_life_table_has_a_source_link(self):
        for code in self.codes:
            self.assertRegex(self.page(code, "home"), r'<caption>[^<]*<a href="[^"]*#data">')

    def test_language_switch_points_to_the_same_page(self):
        for key, path in pages.PATHS.items():
            self.assertIn(f'href="/ms/{path}" hreflang="ms"', self.page("en", key))
            self.assertIn(f'href="/{path}" hreflang="en"', self.page("ms", key))

    def test_static_assets_are_versioned_by_content(self):
        text = self.page(self.default, "home")
        for name in build.STYLESHEETS:
            self.assertIn(f"/static/{name}?v={build.asset_version(build.STATIC / name)}", text)
            self.assertTrue((self.out / "static" / name).exists())
        self.assertTrue((self.out / "static" / build.PRELOAD_FONT).exists())

    def test_attribution_on_every_page(self):
        url = config.get(self.cfg, "site.attribution_url")
        for code in self.codes:
            for key in pages.PAGES:
                self.assertIn(f'<a href="{url}">Data: CoinMarketCap API</a>', self.page(code, key))

    def test_synthetic_notice_follows_the_source(self):
        self.assertIn('class="notice"', self.page(self.default, "home"))
        real = copy.deepcopy(self.model)
        real["source"] = {"kind": "store", "data_receipts": [self.model["receipts"][0]["sha256"]]}
        with tempfile.TemporaryDirectory() as tmp:
            build.build(self.cfg, real, Path(tmp) / "s")
            home = (Path(tmp) / "s" / "index.html").read_text(encoding="utf-8")
            receipts = (Path(tmp) / "s" / "resit" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('class="notice"', home)
        self.assertEqual(receipts.count('class="used"'), 1)

    def test_charts_wide_and_narrow(self):
        text = self.page(self.default, "home")
        for kind in chart.SHAPES:
            self.assertIn(f'class="km km-{kind}"', text)
        self.assertEqual(text.count('class="km-line"'), len(chart.SHAPES))
        data = re.search(r'<script type="application/json" class="curve-data">(.*?)</script>', text, re.S)
        self.assertEqual(len(json.loads(data.group(1))["points"]), len(self.model["overall"]["points"]))


class OutputFolderTest(unittest.TestCase):
    def test_refuses_a_foreign_non_empty_folder(self):
        cfg = config.load()
        doc = build.load_model(config.ROOT / config.get(cfg, "paths.fixture_model"))
        with tempfile.TemporaryDirectory() as tmp:
            foreign = Path(tmp) / "mine"
            foreign.mkdir()
            (foreign / "keep.txt").write_text("x", encoding="utf-8")
            with self.assertRaises(build.BuildError):
                build.build(cfg, doc, foreign)
            self.assertTrue((foreign / "keep.txt").exists())
            build.build(cfg, doc, Path(tmp) / "site")
            build.build(cfg, doc, Path(tmp) / "site")  # its own folder is replaced
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["mine", "site"])

    def test_cli_reports_a_missing_model(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()) as err:
            code = cli.main(["bina", "--model", str(Path(tmp) / "none.json"), "--out", str(Path(tmp) / "s")])
        self.assertEqual(code, 1)
        self.assertIn("aktuari kira", err.getvalue())


class HelpersTest(unittest.TestCase):
    def test_text_escapes_the_template_not_the_values(self):
        t = fmt.Text("en", {"k": "<b>{x}</b> & co"})
        self.assertEqual(t("k", x="<i>1</i>"), "&lt;b&gt;<i>1</i>&lt;/b&gt; &amp; co")

    def test_markdown_subset_escapes_html(self):
        out = fmt.markdown("## Title\n\nA `code` and *em* <script>.\n\n- one\n- two")
        self.assertEqual(
            out,
            "<h2>Title</h2>\n<p>A <code>code</code> and <em>em</em> &lt;script&gt;.</p>\n"
            "<ul><li>one</li><li>two</li></ul>",
        )

    def test_step_path_is_right_continuous(self):
        frame = chart.Frame(chart.SHAPES["wide"], 10)
        vertices = chart.step_path(frame, [0, 2, 5], [1.0, 0.5, 0.25], 8)
        ys = [frame.y(v) for v in (1.0, 0.5, 0.25)]
        expected = [(frame.x(0), ys[0]), (frame.x(2), ys[0]), (frame.x(2), ys[1]), (frame.x(5), ys[1])]
        expected += [(frame.x(5), ys[2]), (frame.x(8), ys[2])]
        self.assertEqual(vertices, expected)

    def test_axis_rounds_up_to_a_tick(self):
        self.assertEqual(chart.axis_max(143.3, 12), 144)
        self.assertEqual(chart.axis_max(0.0, 12), 12)


if __name__ == "__main__":
    unittest.main()
