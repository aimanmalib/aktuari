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

    def test_every_asset_has_a_page_in_every_language(self):
        for row in self.assets.rows:
            for prefix in ("", "/ms"):
                text = self.read(f"{prefix}/aset/{row['id']}/")
                self.assertIn(f'<span class="sym">{row["symbol"]}</span>', text)
                self.assertIn(f'data-proof="/api/bukti/{row["id"]}"', text)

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
        expected = {"inactive": "Inactive on CoinMarketCap", "untracked": "left out of every curve"}
        for status, words in expected.items():
            row = self.pick(lambda r, s=status: r["status"] == s)
            text = self.read(f"/aset/{row['id']}/")
            self.assertIn(f"status-{status}", text)
            self.assertIn(words, text)
        no_birth = self.pick(lambda r: r["birth"] is None)
        self.assertIn("none: left out of the curves", self.read(f"/aset/{no_birth['id']}/"))

    def test_search_page_points_to_a_versioned_index_that_exists(self):
        files = search_index.render(self.assets)
        for prefix in ("", "/ms"):
            text = self.read(f"{prefix}/cari/")
            data = json.loads(re.search(r'class="search-data">(.*?)</script>', text, re.S).group(1))
            self.assertEqual(data["index"], f"/indeks/{{key}}.json?v={search_index.version(files)}")
            self.assertEqual(data["asset"], f"{prefix}/aset/{{id}}/")
            self.assertTrue({row["chain"] for row in self.assets.rows} <= set(data["chains"]))
        for key, text in files.items():
            self.assertEqual((self.out / "indeks" / f"{key}.json").read_text(encoding="utf-8"), text)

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

    def test_horizons_no_group_member_reached_are_not_given_a_share(self):
        def unreached(row):
            entry = next((g for g in self.model["groups"]["quarter"]["groups"] if g["key"] == row["quarter"]), None)
            return (
                entry
                and entry["curve"]
                and any(r["at_risk"] == 0 for r in entry["curve"]["table"] if r["months"] == 24)
            )

        row = self.pick(lambda r: r["quarter"] and unreached(r))
        odds = re.search(r'<table class="groups odds">(.*?)</table>', self.read(f"/aset/{row['id']}/"), re.S).group(1)
        quarter_row = re.search(r"<tr><th scope=\"row\">.*?</tr>", odds.split("<tbody>")[1], re.S).group(0)
        self.assertIn("not yet reached", quarter_row)
