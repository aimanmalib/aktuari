"""Search and asset pages (PRD K10): one page per asset in each language, links to its groups and similar assets,
a versioned search index, and a site that still builds when there is no catalogue yet."""

from __future__ import annotations

import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from aktuari import catalogue, cli, config
from aktuari.site import build, pages, search_index
from aktuari.site.fmt import percent
from tests.test_site import small, small_catalogue


class AssetPagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.model = build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model"))
        cls.catalogue = small_catalogue(cls.cfg)
        cls.assets = catalogue.Assets(cls.catalogue, cls.cfg)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out, assets_document=cls.catalogue)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, url: str) -> str:
        return (self.out / url.split("#")[0].lstrip("/") / "index.html").read_text(encoding="utf-8")

    def pick(self, test) -> dict:
        return next(row for row in self.assets.rows if test(row))

    def test_every_asset_with_a_paged_status_has_a_page_in_every_language(self):
        paged = set(config.get(self.cfg, "assets.page_statuses"))
        self.assertTrue(paged)
        for row in self.assets.rows:
            if row["status"] not in paged:
                self.assertFalse((self.out / "aset" / str(row["id"])).exists(), row)
                continue
            for prefix in ("", "/ms"):
                text = self.read(f"{prefix}/aset/{row['id']}/")
                self.assertIn(f'<span class="sym">{row["symbol"]}</span>', text)
                self.assertIn(f'data-proof="/api/bukti/{row["id"]}"', text)

    def test_the_live_call_names_every_reason_it_can_be_refused_in_each_language(self):
        from aktuari import proof, recorded

        paged = set(config.get(self.cfg, "assets.page_statuses"))
        row = self.pick(lambda r: r["status"] in paged)
        seen = []
        for prefix in ("", "/ms"):
            page = self.read(f"{prefix}/aset/{row['id']}/")
            found = re.search(r'<script type="application/json" class="proof-words">(.*?)</script>', page, re.S)
            words = json.loads(found.group(1))
            self.assertEqual(set(words["reasons"]), {*proof.REASONS, recorded.RECORDED})
            self.assertTrue(all(words["reasons"].values()))
            self.assertIn("{status}", words["live"])
            self.assertIn("{age}", words["cached"])
            self.assertNotIn("{minutes}", json.dumps(words))
            seen.append(words["cached"])
        self.assertNotEqual(*seen)

    def test_group_and_similar_links_lead_to_built_pages(self):
        row = self.pick(lambda r: r["birth"] and len(self.assets.similar(r["id"])) >= 2)
        text = self.read(f"/aset/{row['id']}/")
        for dimension in ("quarter", "tag", "chain"):
            self.assertIn(f'href="/kohort/{dimension}-{row[dimension]}/"', text)
        peers = re.findall(r'<ol class="peers">(.*?)</ol>', text, re.S)[0]
        linked = [int(i) for i in re.findall(r'href="/aset/(\d+)/"', peers)]
        self.assertEqual(linked, [r["id"] for r in self.assets.similar(row["id"])])
        for asset_id in linked:
            self.assertTrue((self.out / "aset" / str(asset_id) / "index.html").exists())

    def test_status_words_follow_the_record(self):
        expected = {"inactive": "Inactive on CoinMarketCap", "active": "Active on CoinMarketCap"}
        for status, words in expected.items():
            row = self.pick(lambda r, s=status: r["status"] == s)
            text = self.read(f"/aset/{row['id']}/")
            self.assertIn(f"status-{status}", text)
            self.assertIn(words, text)
        no_birth = self.pick(lambda r: r["birth"] is None and self.assets.has_page(r))
        self.assertIn("none: not counted in the percentages", self.read(f"/aset/{no_birth['id']}/"))

    def test_search_page_points_to_a_versioned_index_that_exists(self):
        files = search_index.render(self.assets)
        for prefix in ("", "/ms"):
            text = self.read(f"{prefix}/cari/")
            data = json.loads(re.search(r'class="search-data">(.*?)</script>', text, re.S).group(1))
            self.assertEqual(data["index"], f"/indeks/{{key}}.json?v={search_index.version(files)}")
            self.assertEqual(data["asset"], f"{prefix}/aset/{{id}}/")
            self.assertTrue({row["chain"] for row in self.assets.rows} <= set(data["chains"]))
            self.assertEqual(data["paged"], sorted(config.get(self.cfg, "assets.page_statuses")))
            self.assertEqual(data["client"], f"{prefix}/aset/?id={{id}}")
            self.assertNotIn("no_page", data["text"])
        for key, text in files.items():
            self.assertEqual((self.out / "indeks" / f"{key}.json").read_text(encoding="utf-8"), text)

    def test_untracked_assets_have_no_static_page_but_are_in_the_id_index(self):
        row = self.pick(lambda r: r["status"] == "untracked")
        self.assertFalse(self.assets.has_page(row))
        self.assertFalse((self.out / "aset" / str(row["id"])).exists())
        files = search_index.render(self.assets)
        listed = {entry[0] for text in files.values() for entry in json.loads(text)["rows"]}
        self.assertIn(row["id"], listed)
        bucket = row["id"] // config.get(self.cfg, "search.id_bucket")
        by_id = json.loads((self.out / "indeks" / "id" / f"{bucket}.json").read_text(encoding="utf-8"))["rows"]
        self.assertEqual(next(r for r in by_id if r[0] == row["id"])[3], "untracked")

    def test_the_client_page_holds_every_part_it_may_need(self):
        years = [str(y["year"]) for y in self.model["census"]["years"]]
        groups = [f"{d}:{g['key']}" for d, rows in self.model["share"]["groups"].items() for g in rows]
        for prefix in ("", "/ms"):
            text = self.read(f"{prefix}/aset/")
            data = json.loads(re.search(r'class="client-data">(.*?)</script>', text, re.S).group(1))
            self.assertEqual(data["index"].split("?v=")[0], "/indeks/id/{bucket}.json")
            self.assertEqual(data["asset"], f"{prefix}/aset/{{id}}/")
            self.assertEqual(data["dimensions"], ["quarter", "tag", "chain"])
            self.assertEqual(re.findall(r'<template data-year="(\d+)">', text), years)
            self.assertEqual(sorted(re.findall(r'<template data-odds="([^"]+)">', text)), sorted(groups))
            for status in ("active", "inactive", "untracked", "unknown"):
                self.assertIn(f'<template data-lede="{status}">', text)
            self.assertRegex(text, r'<script src="/static/asset-client\.js\?v=[0-9a-f]{12}" defer>')
            self.assertIn('data-proof="/api/bukti/"', text)

    def test_every_asset_page_leads_with_its_year_added(self):
        row = self.pick(lambda r: r["status"] == "active" and r["birth"])
        year = next(y for y in self.model["census"]["years"] if str(y["year"]) == row["birth"][:4])
        text = self.read(f"/aset/{row['id']}/")
        self.assertLess(text.index('id="a-year"'), text.index('id="a-facts"'))
        section = text.split('id="a-year"')[1].split("</section>")[0]
        line = re.sub(r"<[^>]+>", "", section.split('class="year-line">')[1].split("</p>")[0])
        self.assertIn(f"{year['active']:,} of the {year['n']:,} assets CoinMarketCap added in {year['year']}", line)
        self.assertEqual(section.count("<i"), 100 + 3)  # one square per percent, plus the three key swatches
        for status in ("active", "inactive", "untracked"):
            self.assertIn(f">{year['by_status'][status]:,}</a>", section)
        self.assertIn("Inactive is a label CoinMarketCap used before", section)
        no_birth = self.pick(lambda r: r["birth"] is None and self.assets.has_page(r))
        self.assertIn("belongs to no year", self.read(f"/aset/{no_birth['id']}/"))

    def test_home_has_the_search_form(self):
        self.assertIn('<form class="finder" role="search" action="/cari/"', self.read("/"))
        self.assertIn('<form class="finder" role="search" action="/ms/cari/"', self.read("/ms/"))

    def test_without_a_catalogue_there_are_no_asset_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "s"
            written = build.build(self.cfg, small(self.model), out)
            self.assertFalse((out / "aset").exists())
            self.assertIn("not been built yet", (out / "cari" / "index.html").read_text(encoding="utf-8"))
            self.assertNotIn('class="finder"', (out / "index.html").read_text(encoding="utf-8"))
        self.assertEqual(len(written), 2 * len(pages.instances(small(self.model))))

    def test_cli_reports_a_missing_catalogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with redirect_stderr(stderr):
                code = cli.main(["bina", "--fixture", "--catalogue", str(Path(tmp) / "none.json"), "--out", tmp])
        self.assertEqual(code, 1)
        self.assertIn("no asset catalogue", stderr.getvalue())

    def test_groups_give_their_share_or_say_they_are_too_small(self):
        shares = {(d, r["key"]): r for d, rows in self.model["share"]["groups"].items() for r in rows}
        row = self.pick(lambda r: r["quarter"] and shares[("quarter", r["quarter"])]["share"] is None)
        odds = re.search(r'<table class="groups odds">(.*?)</table>', self.read(f"/aset/{row['id']}/"), re.S).group(1)
        quarter_row, tag_row = re.findall(r'<tr><th scope="row">.*?</tr>', odds.split("<tbody>")[1], re.S)[:2]
        self.assertIn("too few for a share", quarter_row)
        tag = shares[("tag", row["tag"])]
        self.assertIn(percent(tag["share"]) if tag["share"] is not None else "too few for a share", tag_row)

    def test_the_quarter_row_counts_the_untracked_assets_of_that_quarter(self):
        row = self.pick(lambda r: r["status"] == "active" and self.assets.left_out_in_quarter(r["quarter"]))
        n = self.assets.left_out_in_quarter(row["quarter"])
        for prefix, words in (
            ("", "untracked, which have no market data and are not counted"),
            ("/ms", "tidak dijejak, tanpa data pasaran dan tidak dikira"),
        ):
            odds = re.search(
                r'<table class="groups odds">(.*?)</table>', self.read(f"{prefix}/aset/{row['id']}/"), re.S
            )
            quarter_row = re.findall(r'<tr><th scope="row">.*?</tr>', odds.group(1).split("<tbody>")[1], re.S)[0]
            self.assertIn(f'href="{prefix}/kohort/quarter-{row["quarter"]}/"', quarter_row)
            self.assertRegex(quarter_row, rf'class="left-out">[^<]*<a class="num"[^>]*>{n:,}</a> {words}')

    def test_the_similar_list_counts_every_status_and_links_untracked_peers_to_the_client_page(self):
        row = self.pick(
            lambda r: (
                self.assets.has_page(r)
                and "untracked" in self.assets.similar_mix(r["id"])
                and any(p["status"] == "untracked" for p in self.assets.similar(r["id"]))
            )
        )
        mix = self.assets.similar_mix(row["id"])
        similar = self.read(f"/aset/{row['id']}/").split('id="a-similar"')[1].split("</section>")[0]
        caption = re.sub(r"<[^>]+>", "", similar.split('class="mix">')[1].split("</p>")[0])
        parts = ", ".join(f"{n:,} {'inactive on CoinMarketCap' if s == 'inactive' else s}" for s, n in mix.items())
        self.assertIn(f"{sum(mix.values()):,} other assets share its quarter, primary tag and chain: {parts}.", caption)
        peer = next(p for p in self.assets.similar(row["id"]) if p["status"] == "untracked")
        self.assertIn(f'href="/aset/?id={peer["id"]}"', similar)
