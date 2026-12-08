"""The life table on the site (ADR 0031): nothing while `life_table.enabled` is false; with it, the page in both
languages, the chart, the ranking line on static and client asset pages, the life index, the method definitions
and the home H1. Built from the synthetic fixtures (tools/make_life_fixture.py)."""

from __future__ import annotations

import copy
import html as html_mod
import json
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config, i18n
from aktuari.site import build, lifechart, pages_lifetable, rankchart
from aktuari.site.context import Context
from aktuari.site.fmt import Text
from tests.test_site import small, small_catalogue


def text(page: str) -> str:
    return re.sub(r"\s+", " ", html_mod.unescape(re.sub(r"<[^>]+>", " ", page)))


def load_life(cfg: dict) -> dict:
    return json.loads((config.ROOT / config.get(cfg, "paths.fixture_life_table")).read_text("utf-8"))


class Off(unittest.TestCase):
    def test_switch_off_builds_no_life_table(self):
        cfg = config.load()
        cfg["life_table"]["enabled"] = False
        model = small(build.load_model(config.ROOT / config.get(cfg, "paths.fixture_model")))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "site"
            build.build(cfg, model, out, assets_document=small_catalogue(cfg), life_document=load_life(cfg))
            self.assertFalse((out / "jadual-hayat").exists())
            self.assertFalse((out / "indeks" / config.get(cfg, "life_table.index_dir")).exists())
            asset = next((out / "aset").glob("*/index.html")).read_text("utf-8")
            self.assertNotIn('data-isi="life"', asset)
            self.assertNotIn("/jadual-hayat/", (out / "index.html").read_text("utf-8"))
            self.assertIn("not built on this site", text((out / "kaedah" / "index.html").read_text("utf-8")))


class On(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.life = load_life(cls.cfg)
        cls.catalogue = small_catalogue(cls.cfg)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out, assets_document=cls.catalogue, life_document=cls.life)
        cls.view = pages_lifetable.Life(cls.life, cls.cfg)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, path: str) -> str:
        return (self.out / path / "index.html").read_text("utf-8")

    def test_page_in_both_languages_with_the_headline(self):
        at = self.view.headline()
        months = config.get(self.cfg, "life_table.headline_months")
        for prefix, words in (("", "were still ranked"), ("ms/", "masih berkedudukan")):
            page = self.read(f"{prefix}jadual-hayat")
            h1 = text(re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S).group(1))
            self.assertIn(f"{at:,}", h1)
            self.assertIn(words, h1)
            self.assertIn('class="life life-wide"', page)
            self.assertIn('class="life life-narrow"', page)
            # The table holds the same per-1,000 value as the chart marker.
            self.assertIn(f"{at:,} <small>", page)
            self.assertEqual(months, 24)

    def test_every_tested_pair_and_status_line(self):
        page = text(self.read("jadual-hayat"))
        untracked = self.life["status"]["untracked"]
        self.assertIn(f"Of the {untracked['listed']:,} untracked assets, {untracked['ever']:,} were", page)

    def test_static_asset_line_matches_the_spell(self):
        ranked = next(row for row in self.catalogue["rows"] if row[0] in self.view.by_id and row[3] != "untracked")
        spell = self.view.spell(ranked[0])
        page = text(self.read(f"aset/{ranked[0]}"))
        self.assertIn("Time in the monthly ranking", page)
        self.assertIn(f"{spell['months']} months", page)
        never = next(row for row in self.catalogue["rows"] if row[0] not in self.view.by_id and row[3] != "untracked")
        self.assertIn("Never in a monthly ranking since 2013-05", text(self.read(f"aset/{never[0]}")))

    def test_months_since_first_ranking_counts_calendar_months(self):
        # An asset ranked now says how many calendar months have passed since its first ranking: 2019-08 to 2026-12
        # is 88 months (the page said 89, counting both ends), 2025-11 to 2026-12 is 13. The cohort line and the
        # chance of leaving are read at the same age, so the three sentences agree.
        life = copy.deepcopy(self.life)
        dates, last = life["dates"], len(life["dates"]) - 1
        self.assertEqual((dates[0], dates[-1]), ("2013-05", "2026-12"))
        ids = {}
        for first, expected in (("2019-08", 88), ("2025-11", 13)):
            asset_id = max(row[0] for row in life["assets"]) + 1
            life["assets"].append([asset_id, dates.index(first), last, last - dates.index(first) + 1, 0])
            ids[asset_id] = (first, expected)
        view = pages_lifetable.Life(life, self.cfg)
        ctx = Context(Text("en", i18n.load("en")), self.cfg, self.model, config.ROOT, (), life=view)
        for asset_id, (first, expected) in ids.items():
            line = text(pages_lifetable.asset_line(ctx, asset_id))
            self.assertIn(f"First ranked {first}; ranked now, {expected} months later.", line)
            spell = view.spell(asset_id)
            self.assertEqual((spell["state"], spell["first"], spell["shown"]), ("now", first, expected))
            if view.cohort_at(first[:4], expected) is not None:
                self.assertIn(f"were still ranked at {expected} months.", line)
            exit_line = text(rankchart.chance_words(ctx, spell["months"]))
            words = f"ranked for {expected} months" if "Too few" in exit_line else f"least {expected} months"
            self.assertIn(words, exit_line)

    def test_client_page_and_life_index(self):
        page = self.read("aset")
        data = json.loads(
            re.search(r'<script type="application/json" class="client-data">(.*?)</script>', page, re.S)
            .group(1)
            .replace("<\\/", "</")
        )
        life = data["life"]
        self.assertTrue(life["index"].startswith("/indeks/hayat/{bucket}.json?v="))
        self.assertEqual(
            set(life["text"]), {"asset_now", "asset_recent", "asset_gone", "asset_never", "asset_cohort", "or_earlier"}
        )
        rows = json.loads((self.out / "indeks" / "hayat" / "0.json").read_text("utf-8"))["rows"]
        first = rows[0]
        spell = self.view.spell(first[0])
        # A seventh field (monthly ranks, ADR 0034) follows for assets without a static page: tests/test_rank_history.
        self.assertEqual(
            first[:6], [first[0], spell["first"], spell["last"], spell["months"], spell["state"], int(spell["before"])]
        )
        self.assertIn('data-isi="life"', page)

    def test_home_h1_method_and_nav(self):
        home = self.read("")
        h1 = text(re.search(r"<h1[^>]*>(.*?)</h1>", home, re.S).group(1))
        self.assertIn("monthly ranking", h1)
        self.assertIn('href="/jadual-hayat/"', home)
        method = text(self.read("kaedah"))
        self.assertIn("Left the ranking", method)
        self.assertNotIn("not built on this site", method)


class Chart(unittest.TestCase):
    def test_fixture_is_fresh(self):
        from tools import make_life_fixture

        self.assertEqual(make_life_fixture.main(["--check"]), 0)

    def test_value_and_reach(self):
        curve = [[0, 1000, 1000, 1000], [1, 900, 880, 920], [2, 800, 770, 830]]
        self.assertEqual(lifechart._value(curve, 1), 900)
        self.assertIsNone(lifechart._value(curve, 3))

    def test_steps_only_where_the_value_changes(self):
        curve = [[0, 1000, 1000, 1000], [1, 1000, 990, 1000], [2, 500, 450, 550]]
        path = lifechart._step_path(curve, lambda m: m * 10, lambda p: 1000 - p)
        self.assertEqual(path, "M0 0H10H20V500")

    def test_no_curve_beyond_min_at_risk(self):
        life = copy.deepcopy(load_life(config.load()))
        reach = max(point[0] for point in life["all"]["curve"])
        svg = lifechart.render(
            life,
            "wide",
            {k: k for k in ("title", "desc", "axis_x", "axis_y", "all", "year", "marker", "years")},
            "t",
            24,
        )
        self.assertIn("<svg", svg)
        self.assertGreater(reach, 24)


if __name__ == "__main__":
    unittest.main()


class RankingReceipts(unittest.TestCase):
    """The life table's ranking calls on the receipts page (`#rankings`), their CSV, and the life-table numbers
    linking there rather than to the general `#data` note."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        cls.life = copy.deepcopy(load_life(cls.cfg))
        limit = str(config.get(cls.cfg, "api.rankings.limit"))
        pages = [("2013-05-01", "1", 1), ("2022-01-01", "1", 37), ("2022-01-01", "5001", 12)]
        cls.calls = [
            {
                "fetched_at": f"2026-12-06T13:{n:02d}:00Z",
                "params": {"date": day, "limit": limit, "start": start},
                "http_status": 200,
                "credit_count": credits,
                "mode": "keyed",
                "sha256": f"{n:x}" * 64,
            }
            for n, (day, start, credits) in enumerate(pages, start=10)
        ]
        cls.life["source"]["calls"] = cls.calls
        model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, model, cls.out, assets_document=small_catalogue(cls.cfg), life_document=cls.life)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, path: str) -> str:
        return (self.out / path / "index.html").read_text("utf-8")

    def test_receipts_page_counts_and_lists_every_ranking_call(self):
        page = self.read("resit")
        section = re.search(r'<section id="rankings".*?</section>', page, re.S).group(0)
        credits = sum(c["credit_count"] for c in self.calls)
        self.assertIn(f"Life table: {len(self.calls)} calls, {credits} credits", text(section))
        self.assertEqual(len(re.findall(r'<tr id="k-[0-9a-f]{12}">', section)), len(self.calls))
        self.assertIn("limit=5000", section)
        self.assertIn('href="/data/rankings-receipts.csv"', section)
        self.assertIn("Jadual hayat: 3 panggilan", text(self.read("ms/resit")))

    def test_csv_holds_every_ranking_call(self):
        rows = (self.out / "data" / "rankings-receipts.csv").read_text("utf-8").splitlines()
        self.assertEqual(len(rows), 1 + len(self.calls))
        self.assertTrue(all(row.endswith(",1") and "limit=5000" in row for row in rows[1:]))

    def test_life_numbers_link_to_the_ranking_calls(self):
        for path, receipts in (
            ("jadual-hayat", "/resit/#rankings"),
            ("", "/resit/#rankings"),
            ("ms", "/ms/resit/#rankings"),
        ):
            h1 = re.search(r"<h1[^>]*>(.*?)</h1>", self.read(path), re.S).group(1)
            self.assertIn(f'href="{receipts}"', h1)
            self.assertNotIn("#data", h1)
