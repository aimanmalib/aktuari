"""Survivorship bias, measured (ADR 0042): the life table counted over the assets active today and over every asset.
Hand-counted fixture, no API call; and the `/jadual-hayat/#survivorship` section in both languages, built from the
synthetic life-table fixture."""

from __future__ import annotations

import copy
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config, survivorship
from aktuari.site import build
from tests.test_site import small, small_catalogue
from tests.test_site_lifetable import load_life

# 40 monthly snapshots (indexes 0..39); with exit_after_missing 3 an asset last ranked at index 36 or earlier left.
DATES = [f"{2013 + (4 + i) // 12:04d}-{(4 + i) % 12 + 1:02d}" for i in range(40)]
ASSETS = [
    [1, 1, 39, 39, 0],  # active today, still ranked: 39 months
    [2, 2, 39, 38, 0],  # active today, still ranked: 38 months
    [3, 1, 10, 10, 0],  # inactive today, left after 10 months
    [4, 1, 20, 20, 0],  # untracked today, left after 20 months
    [5, 3, 39, 37, 0],  # not in the catalogue, still ranked: 37 months
    [6, 0, 39, 40, 0],  # in the first snapshot: left out of every curve
]
STATUSES = {1: "active", 2: "active", 3: "inactive", 4: "untracked", 6: "active"}


def settings() -> dict:
    cfg = copy.deepcopy(config.load())
    cfg["survivorship"].update({"statuses": ["active"], "months": 24})
    cfg["life_table"].update({"exit_after_missing": 3, "exclude_first_snapshot": True, "min_at_risk": 1, "per": 1000})
    return cfg


def document(all_per: int = 600) -> dict:
    return {"dates": DATES, "assets": ASSETS, "all": {"horizons": [{"months": 24, "per": all_per}]}}


class Counting(unittest.TestCase):
    def setUp(self):
        self.result = survivorship.compute(document(), STATUSES, settings())

    def test_survivors_only_sees_no_exit(self):
        survivors = self.result["survivors"]
        self.assertEqual((survivors["n"], survivors["exited"], survivors["per"]), (2, 0, 1000))

    def test_every_asset_counts_the_ones_that_left(self):
        # Kaplan-Meier by hand: 5 at risk, exit at 10 -> 4/5; 4 at risk, exit at 20 -> 4/5 * 3/4 = 0.6
        every = self.result["every"]
        self.assertEqual((every["n"], every["exited"], every["per"]), (5, 2, 600))
        self.assertLess(every["lo"], 600)
        self.assertGreater(every["hi"], 600)

    def test_survivors_only_is_higher_than_every_asset(self):
        self.assertGreater(self.result["survivors"]["per"], self.result["every"]["per"])

    def test_every_asset_equals_the_life_table_and_a_different_one_does_not(self):
        self.assertTrue(survivorship.matches_table(self.result, document(600)))
        self.assertFalse(survivorship.matches_table(self.result, document(601)))

    def test_no_share_when_too_few_are_still_at_risk(self):
        cfg = settings()
        cfg["life_table"]["min_at_risk"] = 3
        survivors = survivorship.compute(document(), STATUSES, cfg)["survivors"]
        self.assertEqual((survivors["n"], survivors["per"]), (2, None))

    def test_no_result_without_asset_spells(self):
        self.assertIsNone(survivorship.compute({"dates": DATES, "assets": []}, STATUSES, settings()))

    def test_config_is_checked(self):
        self.assertEqual(survivorship.config_errors(config.load()), [])
        cfg = settings()
        cfg["survivorship"].update({"statuses": [], "months": 0})
        self.assertEqual(len(survivorship.config_errors(cfg)), 2)


def with_life_assets(catalogue: dict, life: dict) -> dict:
    """The small catalogue plus one row per life-table asset it lacks, `active` when still ranked in the last
    snapshot and `untracked` otherwise - the shape of the real catalogue, where almost no asset that left is active."""
    fields, last = catalogue["fields"], len(life["dates"]) - 1
    known = {row[fields.index("id")] for row in catalogue["rows"]}
    template = catalogue["rows"][0]
    rows = list(catalogue["rows"])
    for asset_id, _first, last_ranked, *_ in life["assets"]:
        if asset_id in known:
            continue
        row = list(template)
        row[fields.index("id")] = asset_id
        row[fields.index("symbol")] = f"S{asset_id}"
        row[fields.index("name")] = f"Sample {asset_id}"
        row[fields.index("status")] = "active" if last_ranked == last else "untracked"
        rows.append(row)
    return {**catalogue, "rows": rows}


class OnTheSite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.cfg["life_table"]["enabled"] = True
        model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.life = load_life(cls.cfg)
        cls.catalogue = with_life_assets(small_catalogue(cls.cfg), cls.life)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, model, cls.out, assets_document=cls.catalogue, life_document=cls.life)
        fields = cls.catalogue["fields"]
        statuses = {r[fields.index("id")]: r[fields.index("status")] for r in cls.catalogue["rows"]}
        cls.result = survivorship.compute(cls.life, statuses, cls.cfg)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_fixture_has_a_survivors_share(self):
        self.assertIsNotNone(self.result["survivors"]["per"])
        self.assertTrue(survivorship.matches_table(self.result, self.life))

    def test_life_table_page_prints_both_numbers_in_both_languages(self):
        for prefix, words in (("", "Count only the assets active"), ("ms/", "Kira hanya aset yang aktif")):
            page = (self.out / f"{prefix}jadual-hayat" / "index.html").read_text("utf-8")
            section = re.search(r'<section aria-labelledby="survivorship">(.*?)</section>', page, re.S).group(1)
            self.assertIn('id="survivorship"', section)
            self.assertIn(words, section)
            for row in (self.result["survivors"], self.result["every"]):
                self.assertIn(f"{row['per']:,}</a> per 1,000", section)
            self.assertEqual(section.count("<li"), 2)

    def test_the_client_card_links_to_the_section(self):
        page = (self.out / "aset" / "index.html").read_text("utf-8")
        self.assertIn('jadual-hayat/#survivorship"', page)
