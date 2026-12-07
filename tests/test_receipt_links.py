"""PRD H6: every number on a finding page links to the receipts (tools/receipt_links.py measures it on a built site)."""

from __future__ import annotations

import contextlib
import copy
import io
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import config
from aktuari.site import build, pages_receipts
from tests.test_site import small_catalogue
from tools import receipt_links


def counted(html: str) -> receipt_links.PageCount:
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "index.html"
        page.write_text(html, encoding="utf-8")
        return receipt_links.check_page(page, 0.95)


class ToolTest(unittest.TestCase):
    def test_an_unlinked_number_and_a_chart_without_receipts_are_named(self):
        count = counted(
            '<main><p>On 2026-11-23, <a class="num" href="/resit/#data">18.2%</a> (95% CI '
            '<a href="/ms/resit/#data">17.4–18.9%</a>) of <span data-name>2021 Q4</span>, '
            "df 1</p><figure><figcaption>Chart</figcaption><svg><text>50%</text></svg></figure></main>"
        )
        self.assertEqual((count.linked, count.definitions), (3, 1))
        self.assertEqual([item.split(" in ")[0] for item in count.unlinked], ["'2026'", "'11'", "'23'", "'1'"])
        self.assertEqual((count.charts, count.charts_unlinked), (1, 1))

    def test_a_chart_with_a_receipts_link_in_its_caption_passes(self):
        count = counted(
            '<main><figure><figcaption>Chart · <a href="/resit/#data">receipts</a></figcaption>'
            "<svg><text>25%</text></svg></figure></main>"
        )
        self.assertEqual((count.numbers, count.charts, count.charts_unlinked), (0, 1, 0))

    def test_a_link_elsewhere_does_not_count_as_a_receipt(self):
        count = counted('<main><a href="/kohort/chain-native/">2,145</a></main>')
        self.assertEqual(len(count.unlinked), 1)


class FindingPagesTest(unittest.TestCase):
    """The finding pages of the fixture, built as if from stored responses so the sources list is drawn."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        model = copy.deepcopy(build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model")))
        model["source"] = {"kind": "store", "data_receipts": sorted(r["sha256"] for r in model["receipts"])}
        cls.model = model
        cls.tmp = tempfile.TemporaryDirectory()
        cls.site = Path(cls.tmp.name) / "s"
        build.build(cls.cfg, model, cls.site, assets_document=small_catalogue(cls.cfg, first=20))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_number_on_every_finding_page_links_to_receipts(self):
        pages = receipt_links.finding_pages(self.site)
        codes = config.get(self.cfg, "site.locales")
        self.assertEqual(len(pages), len(self.model["findings"]) * len(codes))
        for page in pages:
            count = receipt_links.check_page(page, config.get(self.cfg, "definitions.confidence_level"))
            self.assertEqual(count.unlinked, [], page)
            self.assertEqual((count.charts, count.charts_unlinked), (1, 0), page)
            self.assertGreater(count.linked, 10, page)

    def test_sources_name_each_endpoint_with_a_link_to_its_calls(self):
        page = (self.site / "dapatan" / self.model["findings"][0]["id"] / "index.html").read_text(encoding="utf-8")
        api = self.cfg["api"]
        share = {api["map"]["path"], api["info"]["path"]}
        listed = pages_receipts.used_by_endpoint(self.model, share)
        self.assertEqual({endpoint for endpoint, _ in listed}, share & {r["endpoint"] for r in self.model["receipts"]})
        self.assertTrue(listed)
        for endpoint, _ in listed:
            self.assertIn(f'href="/resit/#{pages_receipts.list_id(endpoint)}"><code>{endpoint}</code>', page)
        for endpoint in {r["endpoint"] for r in self.model["receipts"]} - share:
            self.assertNotIn(f"<code>{endpoint}</code>", page.split('id="d-terms"')[1])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(receipt_links.main([str(self.site)]), 0)
        self.assertIn(" 0 unlinked; ", out.getvalue())

    def test_only_the_receipts_the_numbers_came_from_are_listed(self):
        model = {**self.model, "source": {"kind": "store", "data_receipts": [self.model["receipts"][0]["sha256"]]}}
        grouped = pages_receipts.used_by_endpoint(model)
        self.assertEqual([len(calls) for _, calls in grouped], [1])

    def page(self, *parts: str) -> str:
        return (self.site.joinpath(*parts) / "index.html").read_text(encoding="utf-8")

    def test_census_counts_link_to_the_map_calls(self):
        """A count by listing status comes from the map responses alone, so it opens that endpoint's calls."""
        anchor = pages_receipts.list_id(self.cfg["api"]["map"]["path"])
        statuses = len(self.cfg["api"]["map"]["listing_statuses"])
        for code, prefix in (("en", ""), ("ms", "ms")):
            home, cohorts = self.page(prefix), self.page(prefix, "kohort")
            href = f'class="num" href="/{prefix + "/" if prefix else ""}resit/#{anchor}"'
            # the opening (the rest, then each status but active), the census caption (n), the live tally (each status)
            self.assertEqual(home.count(href), 2 * statuses + 1, code)
            census = cohorts.split('id="c-census"')[1].split("</p>")[0]
            self.assertEqual(census.count(href), statuses + 1, code)

    def test_the_data_section_links_each_endpoint_behind_the_numbers(self):
        data = self.page("resit").split('id="data"')[1].split("</section>")[0]
        for endpoint, _ in pages_receipts.used_by_endpoint(self.model):
            self.assertIn(f'href="/resit/#{pages_receipts.list_id(endpoint)}"><code>{endpoint}</code>', data)

    def test_every_number_points_at_an_anchor_its_receipts_page_has(self):
        ids = {}
        for path in self.site.rglob("index.html"):
            for href in set(re.findall(r'class="num" href="([^"#]*resit/)#([^"]+)"', path.read_text(encoding="utf-8"))):
                page, anchor = href
                if page not in ids:
                    text = (self.site / page.strip("/") / "index.html").read_text(encoding="utf-8")
                    ids[page] = set(re.findall(r'id="([^"]+)"', text))
                self.assertIn(anchor, ids[page], f"{path}: {page}#{anchor}")
        self.assertTrue(ids)


if __name__ == "__main__":
    unittest.main()
