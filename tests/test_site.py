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
from aktuari.site import build, downloads, fmt, pages, pages_receipts, sharechart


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
        # The life table page is built only with a life table (tests/test_site_lifetable.py).
        self.assertEqual({key for key, _ in instances}, set(pages.PAGES) - {"lifetable", "portfolio"})
        for code in self.codes:
            for key, slug in instances:
                text = self.page(code, key, slug)
                self.assertIn(f'<html lang="{code}">', text)
                # The search box settings (JSON for the script) keep their placeholders on purpose.
                visible = re.sub(r'<script type="application/json".*?</script>', "", text, flags=re.S)
                found = re.search(r"\{[a-z_]+\}", visible)
                self.assertIsNone(found, f"unfilled placeholder in {code}/{key}/{slug}")

    def test_the_fate_finding_is_a_card_and_a_marked_row(self):
        found = self.model["fate_finding"]
        self.assertTrue(found, "the fixture must carry a fate finding")
        for code in self.codes:
            prefix = "" if code == self.default else f"/{code}"
            listing = self.page(code, "findings")
            self.assertIn(f'href="{prefix}/nasib/#fate-finding"', listing)
            self.assertIn(found["date"], listing)
            table = self.page(code, "fate")
            self.assertEqual(table.count('id="fate-finding" class="is-here"'), 1)
            self.assertIn('<tr id="fate-finding" class="is-here"><th scope="row">', table)

    def test_the_fate_chart_marks_the_share_still_in_todays_top(self):
        rows = self.model["fate"]["rows"]
        marked = [r for r in rows if r["still_top"]]
        self.assertTrue(marked, "the fixture must carry a snapshot with assets still in the top list")
        for code in self.codes:
            text = self.page(code, "fate")
            # One band per marked row in each of the two chart shapes, and one legend entry.
            self.assertEqual(text.count('class="bars-inner still-top"'), 2 * len(marked))
            self.assertEqual(text.count('class="swatch swatch-still-top"'), 1)

    def test_method_and_finding_pages_state_the_era_split(self):
        census, year = self.model["census"], config.get(self.cfg, "census.era_year")
        before = sum(r["by_status"]["inactive"] for r in census["years"] if r["year"] < year)
        since = sum(r["by_status"]["untracked"] for r in census["years"] if r["year"] >= year)
        total = census["overall"]["by_status"]
        era = (
            rf"{before:,}</a> of the [^>]*>{total['inactive']:,}</a> inactive assets were added before [^.]*{year}"
            rf"[^;]*; [^>]*>{since:,}</a> of the [^>]*>{total['untracked']:,}</a> untracked assets"
        )
        method = self.page(self.default, "method")
        self.assertIn("API v1.15.0 on 10 July 2019", method)
        self.assertRegex(method, era)
        self.assertTrue(self.model["findings"])
        for found in self.model["findings"]:
            text = self.page(self.default, "finding", found["id"])
            self.assertRegex(text, r"<dt>Left out</dt><dd>Untracked assets are in neither share\.")
            self.assertRegex(text, era)
            self.assertIn(f'<a class="num" href="/resit/#data">{year}</a>', text)
            self.assertIn("<dt>Dikecualikan</dt>", self.page("ms", "finding", found["id"]))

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
        cfg = {**self.cfg, "receipts": {**self.cfg["receipts"], "open_up_to": 1}}
        with tempfile.TemporaryDirectory() as tmp:
            build.build(cfg, small(self.model), Path(tmp) / "s")
            text = (Path(tmp) / "s" / "resit" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<details class="call-list" id="e-v1-cryptocurrency-map">', text)

    def test_receipts_page_lists_the_newest_calls_and_the_csv_holds_every_call(self):
        newest = 2
        cfg = {**self.cfg, "receipts": {**self.cfg["receipts"], "rows_per_endpoint": newest}}
        model = small(self.model)
        with tempfile.TemporaryDirectory() as tmp:
            build.build(cfg, model, Path(tmp) / "s")
            text = (Path(tmp) / "s" / "resit" / "index.html").read_text(encoding="utf-8")
            table = (Path(tmp) / "s" / "data" / downloads.RECEIPTS_CSV).read_text(encoding="utf-8")
        groups = pages_receipts.by_endpoint(model["receipts"])
        self.assertTrue(any(len(calls) > newest for _, calls in groups), "the fixture needs a long endpoint")
        folds = dict(re.findall(r'<details class="call-list" id="(e-[a-z0-9-]+)"[^>]*>(.*?)</details>', text, re.S))
        for endpoint, calls in groups:
            ids = re.findall(r'<tr id="r-([0-9a-f]{12})">', folds[pages_receipts.list_id(endpoint)])
            self.assertEqual(ids, [r["sha256"][:12] for r in calls[-newest:]], endpoint)
            if len(calls) > newest:
                self.assertIn(f"{newest} of {len(calls)} calls", folds[pages_receipts.list_id(endpoint)])
        self.assertIn(f'href="/data/{downloads.RECEIPTS_CSV}"', text)
        rows = list(csv.DictReader(io.StringIO(table)))
        self.assertEqual(tuple(rows[0]), downloads.RECEIPT_COLUMNS)
        self.assertEqual(sorted(r["sha256"] for r in rows), sorted(r["sha256"] for r in model["receipts"]))
        self.assertNotIn(config.get(self.cfg, "api.key_header"), table)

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
            # One per share dimension plus the census table (by year added) and the active share table (ADR 0044).
            self.assertEqual(len(notes), len(self.model["share"]["groups"]) + 2)

    def test_language_switch_points_to_the_same_page(self):
        for key, slug in self.instances:
            # The not-found page links the other language's home page (tests/test_not_found.py).
            path = "" if key == "notfound" else pages.PATHS[key].replace("{slug}", slug)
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


if __name__ == "__main__":
    unittest.main()
