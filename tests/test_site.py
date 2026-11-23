"""Static site: every page in every locale, numbers linked to their source (PRD H6), safe output folder."""

from __future__ import annotations

import copy
import csv
import io
import re
import tempfile
import unittest
from contextlib import redirect_stderr
from html.parser import HTMLParser
from pathlib import Path

from aktuari import catalogue, cli, config
from aktuari.site import build, chart, downloads, fmt, pages, pages_receipts, sharechart


class Collector(HTMLParser):
    """Tags with their attributes, in document order."""

    def __init__(self):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def having_class(self, name: str) -> list[tuple[str, dict]]:
        return [(t, a) for t, a in self.tags if name in (a.get("class") or "").split()]


def small(document: dict) -> dict:
    """The fixture without group and finding pages: for tests about the builder itself, which need no 140 pages."""
    out = copy.deepcopy(document)
    for summary in out["groups"].values():
        summary["groups"] = []
    for dimension in out["share"]["groups"]:
        out["share"]["groups"][dimension] = []
    out["findings"] = []
    return out


def small_catalogue(cfg: dict, first: int = 150) -> dict:
    """The fixture catalogue cut to its first ids plus every asset sharing the repeated sample symbol: enough for
    every kind of asset page without building ten thousand of them in each test run."""
    document = build.load_catalogue(config.ROOT / config.get(cfg, "paths.fixture_catalogue"))
    shared = {row[0] for row in document["rows"] if row[1] == "SAMPLE"}
    return {**document, "rows": [row for row in document["rows"] if row[0] <= first or row[0] in shared]}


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
        cls.catalogue = small_catalogue(cls.cfg)
        cls.assets = catalogue.Assets(cls.catalogue, cls.cfg)
        cls.instances = pages.instances(cls.model, cls.assets)
        cls.written = build.build(cls.cfg, cls.model, cls.out, assets_document=cls.catalogue)
        cls.codes = config.get(cls.cfg, "site.locales")
        cls.default = config.get(cls.cfg, "site.default_locale")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def page(self, code: str, key: str, slug: str = "") -> str:
        prefix = "" if code == self.default else f"{code}/"
        path = pages.PATHS[key].replace("{slug}", slug)
        return (self.out / prefix / path / "index.html").read_text(encoding="utf-8")

    def test_every_page_in_every_locale(self):
        instances = self.instances
        self.assertEqual(len(self.written), len(self.codes) * len(instances))
        self.assertEqual({key for key, _ in instances}, set(pages.PAGES))
        for code in self.codes:
            for key, slug in instances:
                text = self.page(code, key, slug)
                self.assertIn(f'<html lang="{code}">', text)
                # The search box settings (JSON for the script) keep their placeholders on purpose.
                visible = re.sub(r'<script type="application/json".*?</script>', "", text, flags=re.S)
                found = re.search(r"\{[a-z_]+\}", visible)
                self.assertIsNone(found, f"unfilled placeholder in {code}/{key}/{slug}")

    def test_numbers_link_to_their_source(self):
        for code in self.codes:
            receipts = pages.Context(fmt.Text(code, {}), self.cfg, self.model, config.ROOT, ()).href(
                "receipts", anchor=pages.DATA_ANCHOR
            )
            for key, slug in self.instances:
                nums = parse(self.page(code, key, slug)).having_class("num")
                if key in ("home", "search", "asset", "method", "cohort", "finding", "fate"):
                    self.assertTrue(nums, f"no published numbers on {code}/{key}/{slug}")
                for tag, attrs in nums:
                    self.assertEqual((tag, attrs.get("href")), ("a", receipts))
        instances = self.instances
        en = [len(parse(self.page(self.default, k, s)).having_class("num")) for k, s in instances]
        for code in self.codes:
            self.assertEqual([len(parse(self.page(code, k, s)).having_class("num")) for k, s in instances], en)

    def test_receipts_page_lists_every_call_and_the_data_source(self):
        text = self.page(self.default, "receipts")
        rows = re.findall(r'<tr id="r-[0-9a-f]{12}">', text)
        self.assertEqual(len(rows), len(self.model["receipts"]))
        self.assertIn(f'id="{pages.DATA_ANCHOR}"', text)
        self.assertNotIn(config.get(self.cfg, "api.key_header"), text)

    def test_receipts_page_sums_calls_by_endpoint_and_folds_long_lists(self):
        text = self.page(self.default, "receipts")
        endpoints = {r["endpoint"] for r in self.model["receipts"]}
        summary = re.search(r'<table class="ledger endpoints">(.*?)</table>', text, re.S).group(1)
        self.assertEqual(len(re.findall(r'<th scope="row">', summary)), len(endpoints))
        total = sum(r.get("credit_count") or 0 for r in self.model["receipts"])
        self.assertIn(f"{len(self.model['receipts'])} calls, {total} credits", text)
        folds = re.findall(r'<details class="call-list" id="(e-[a-z0-9-]+)"( open)?>(.*?)</details>', text, re.S)
        self.assertEqual(len(folds), len(endpoints))
        limit = config.get(self.cfg, "receipts.open_up_to")
        for fold_id, opened, body in folds:
            self.assertIn(f'href="#{fold_id}"', summary)
            self.assertEqual(bool(opened), len(re.findall(r'<tr id="r-', body)) <= limit)

    def test_receipts_fold_an_endpoint_with_more_calls_than_the_limit(self):
        cfg = {**self.cfg, "receipts": {"open_up_to": 1}}
        with tempfile.TemporaryDirectory() as tmp:
            build.build(cfg, small(self.model), Path(tmp) / "s")
            text = (Path(tmp) / "s" / "resit" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<details class="call-list" id="e-v1-cryptocurrency-map">', text)

    def test_receipt_spans_and_counts_read_naturally(self):
        def call(at):
            return {"fetched_at": at}

        same_day = pages_receipts._span(call("2026-11-23T09:30:01Z"), call("2026-11-23T09:43:59Z"))
        self.assertEqual(same_day, "2026-11-23 09:30–09:43")
        self.assertEqual(pages_receipts._span(call("2026-11-23T09:30Z"), call("2026-11-23T09:30Z")), "2026-11-23 09:30")
        two_days = pages_receipts._span(call("2026-11-22T23:59Z"), call("2026-11-23T00:01Z"))
        self.assertEqual(two_days, "2026-11-22 23:59 – 2026-11-23 00:01")
        text = self.page(self.default, "receipts")
        counts = re.findall(r'<summary><code>[^<]*</code> <span class="muted">([^<]*)</span>', text)
        self.assertTrue(counts)
        self.assertNotIn("1 calls", counts)

    def test_share_tables_have_a_source_link(self):
        for code in self.codes:
            text = self.page(code, "cohorts")
            notes = re.findall(r'<p class="caption" id="c-[a-z]+-note">[^<]*<a href="[^"]*#data">', text)
            self.assertEqual(len(notes), len(self.model["share"]["groups"]))

    def test_language_switch_points_to_the_same_page(self):
        for key, slug in self.instances:
            path = pages.PATHS[key].replace("{slug}", slug)
            self.assertIn(f'href="/ms/{path}" hreflang="ms"', self.page("en", key, slug))
            self.assertIn(f'href="/{path}" hreflang="en"', self.page("ms", key, slug))

    def test_static_assets_are_versioned_by_content(self):
        text = self.page(self.default, "home")
        for name in build.STYLESHEETS:
            self.assertIn(f"/static/{name}?v={build.asset_version(build.STATIC / name)}", text)
            self.assertTrue((self.out / "static" / name).exists())
        self.assertTrue((self.out / "static" / build.PRELOAD_FONT).exists())

    def test_attribution_on_every_page(self):
        url = config.get(self.cfg, "site.attribution_url")
        for code in self.codes:
            for key, slug in self.instances:
                self.assertIn(f'<a href="{url}">Data: CoinMarketCap API</a>', self.page(code, key, slug))

    def test_synthetic_notice_follows_the_source(self):
        self.assertIn('class="notice"', self.page(self.default, "home"))
        real = small(self.model)
        real["source"] = {"kind": "store", "data_receipts": [self.model["receipts"][0]["sha256"]]}
        with tempfile.TemporaryDirectory() as tmp:
            build.build(self.cfg, real, Path(tmp) / "s")
            home = (Path(tmp) / "s" / "index.html").read_text(encoding="utf-8")
            receipts = (Path(tmp) / "s" / "resit" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('class="notice"', home)
        self.assertEqual(receipts.count('class="used"'), 1)

    def test_share_charts_wide_and_narrow(self):
        home = self.page(self.default, "home")
        for kind in sharechart.FONT:
            self.assertIn(f'class="share share-timeline share-{kind}"', home)
        drawn = [r for r in self.model["share"]["groups"]["quarter"] if r["share"] is not None]
        self.assertEqual(home.count('class="share-dot"'), len(drawn) * len(sharechart.FONT))
        self.assertNotIn('class="km', home)
        cohorts = self.page(self.default, "cohorts")
        for kind in sharechart.FONT:
            self.assertIn(f'class="share share-ladder share-{kind}"', cohorts)

    def test_group_page_singles_out_its_group(self):
        row = next(r for r in self.model["share"]["groups"]["tag"] if r["share"] is not None)
        text = self.page(self.default, "cohort", f"tag-{row['key']}")
        self.assertEqual(text.count('class="share-mark is-here"'), len(sharechart.FONT))
        self.assertIn('<tr class="is-here">', text)
        self.assertIn(fmt.percent(row["share"]), text)

    def test_group_too_small_for_a_share_shows_counts_only(self):
        row = next(r for r in self.model["share"]["groups"]["quarter"] if r["share"] is None and r["n"])
        text = self.page(self.default, "cohort", f"quarter-{row['key']}")
        lede = re.search(r'<p class="lede">(.*?)</p>', text, re.S).group(1)
        self.assertIn(fmt.integer(row["n"]), lede)
        self.assertIn("no share is given", lede)
        self.assertNotIn("Inactive share", lede)

    def test_shares_csv_holds_derived_statistics_only(self):
        rows = list(csv.reader(io.StringIO((self.out / "data" / "shares.csv").read_text(encoding="utf-8"))))
        self.assertEqual(tuple(rows[0]), downloads.SHARE_COLUMNS)
        groups = sum(len(g) for g in self.model["share"]["groups"].values())
        self.assertEqual(len(rows), 1 + 1 + groups)
        self.assertEqual(
            rows[1][:4],
            ["all", "all", str(self.model["share"]["overall"]["n"]), str(self.model["share"]["overall"]["inactive"])],
        )
        few = [r for r in rows[2:] if int(r[2]) < self.model["share"]["min_n"]]
        self.assertTrue(few)
        self.assertTrue(all(r[4:] == ["", "", ""] for r in few))
        self.assertFalse((self.out / "data" / "curves.csv").exists())


class OutputFolderTest(unittest.TestCase):
    def test_refuses_a_foreign_non_empty_folder(self):
        cfg = config.load()
        doc = small(build.load_model(config.ROOT / config.get(cfg, "paths.fixture_model")))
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

    def test_thin_keeps_the_last_step_in_each_column(self):
        points = [
            [0, 1.0, 1.0, 1.0],
            [0.1, 0.9, 0.8, 1.0],
            [0.2, 0.8, 0.7, 0.9],
            [5.0, 0.5, 0.4, 0.6],
            [9.9, 0.2, 0.1, 0.3],
        ]
        self.assertEqual(chart.thin(points, 10, 10), [points[0], points[2], points[3], points[4]])
        self.assertEqual(chart.thin(points[:2], 10, 10), points[:2])

    def test_axis_rounds_up_to_a_tick(self):
        self.assertEqual(chart.axis_max(143.3, 12), 144)
        self.assertEqual(chart.axis_max(0.0, 12), 12)


if __name__ == "__main__":
    unittest.main()
