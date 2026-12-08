"""The /kohort/ page leads with the share active out of every listed status (ADR 0044): by year added, primary tag
and chain, before the census and the inactive share by quarter, tag and chain."""

from __future__ import annotations

import copy
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config
from aktuari.site import build, fmt, sharechart
from tests.test_site import small, small_catalogue


class ActiveSharePageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.model = small(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out, assets_document=small_catalogue(cls.cfg))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, path: str) -> str:
        return (self.out / path / "index.html").read_text("utf-8")

    def test_first_heading_is_the_active_share_in_both_languages(self):
        for prefix in ("", "ms/"):
            page = self.read(prefix + "kohort")
            ids = re.findall(r'<h2 id="([^"]+)"', page)
            self.assertEqual(ids[0], "c-active-share")
            self.assertLess(ids.index("c-active-share"), ids.index("c-census"))
            self.assertLess(ids.index("c-census"), ids.index("c-quarter"))

    def test_one_ladder_per_dimension_with_every_group(self):
        page = self.read("kohort")
        census = self.model["census"]
        drawn_years = [r for r in census["years"] if r["share"] is not None]
        for dimension, rows in (
            ("year", drawn_years),
            ("tag", census["groups"]["tag"]),
            ("chain", census["groups"]["chain"]),
        ):
            figure = re.search(
                rf'<figure class="plate share-plate" id="c-active-{dimension}">(.*?)</figure>', page, re.S
            )
            self.assertIsNotNone(figure, dimension)
            self.assertEqual(figure.group(1).count('class="share-mark'), len(rows) * len(sharechart.FONT))
        section = page[page.index('id="c-active-share"') : page.index('id="c-census"')]
        for row in census["groups"]["chain"]:
            if row["share"] is not None:
                self.assertIn(fmt.percent(row["share"]), section)

    def test_the_inactive_charts_explain_the_label_era(self):
        page = self.read("kohort")
        quarter = page[page.index('<h2 id="c-quarter">') :]
        era = str(config.get(self.cfg, "census.era_year"))
        self.assertRegex(quarter[:2000], rf"Inactive is mostly a label of the years before {era}")

    def test_a_model_without_census_groups_has_no_active_section(self):
        old = copy.deepcopy(self.model)
        del old["census"]["groups"]
        with tempfile.TemporaryDirectory() as tmp:
            build.build(self.cfg, old, Path(tmp) / "s", assets_document=small_catalogue(self.cfg))
            page = (Path(tmp) / "s" / "kohort" / "index.html").read_text("utf-8")
        self.assertNotIn('id="c-active-share"', page)
        self.assertIn('id="c-census"', page)


if __name__ == "__main__":
    unittest.main()
