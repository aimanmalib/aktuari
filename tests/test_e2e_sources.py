"""The browser checks pick their pages the same way from a site folder and from a live URL (e2e/sources.py)."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("e2e_sources", Path(__file__).parent.parent / "e2e" / "sources.py")
sources = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sources)


def page(path: Path, text: str) -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / "index.html").write_text(text, encoding="utf-8")


class SourcesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        r = self.root
        index = '<a href="/kohort/">x</a><a href="/kohort/b/">b</a><a href="/kohort/a/">a</a><a href="/kohort/b/">'
        page(r / "kohort", index)
        page(r / "kohort" / "a", '<g class="share-mark is-here"><title>a</title><circle class="share-dot"/></g>')
        page(r / "kohort" / "b", '<g class="share-mark is-here"><title>b</title><rect class="share-n"/></g>')
        page(r / "dapatan", '<a href="/dapatan/f1/">f</a>')
        rows = [
            [1, "X", "X one", "untracked", "2021-01-01", "c"],
            [2, "X", "X two", "inactive", "", "c"],
            [3, "Y", "Y", "active", "", "c"],
            [4, "Z", "Z", "inactive", "", "c"],
        ]
        (r / "indeks").mkdir()
        (r / "indeks" / "x.json").write_text(json.dumps({"rows": rows[:2]}), encoding="utf-8")
        (r / "indeks" / "y.json").write_text(json.dumps({"rows": rows[2:3]}), encoding="utf-8")
        (r / "indeks" / "z.json").write_text(json.dumps({"rows": rows[3:]}), encoding="utf-8")
        page(r / "aset" / "2", "<p>no peers</p>")
        page(r / "aset" / "3", '<ul class="peers"></ul>')
        page(r / "aset" / "4", "<p>no peers</p>")

    def tearDown(self):
        self._tmp.cleanup()

    def test_links_keep_page_order_without_repeats_or_the_index_itself(self):
        self.assertEqual(sources.links(sources.Folder(self.root), "kohort"), ["/kohort/b/", "/kohort/a/"])

    def test_pages_pick_drawn_and_undrawn_groups_and_the_assets_in_both_languages(self):
        got = sources.pages(sources.Folder(self.root), "X")
        english = sources.FIXED + ["/kohort/a/", "/kohort/b/", "/dapatan/f1/", "/cari/?q=X", "/aset/2/", "/aset/3/"]
        english.append("/aset/4/")  # an untracked asset has no static page; the shared symbol skips it
        english.append("/aset/?id=1")  # it opens the client-rendered page instead (ADR 0030)
        self.assertEqual(got, english + ["/ms" + p for p in english])

    def test_missing_page_reads_as_none(self):
        self.assertIsNone(sources.Folder(self.root).read("/nasib/"))

    def test_source_chooses_live_for_urls_only(self):
        self.assertIsInstance(sources.source("https://example.test"), sources.Live)
        self.assertIsInstance(sources.source(str(self.root)), sources.Folder)
        with self.assertRaises(ValueError):
            sources.Live("file:///etc")


if __name__ == "__main__":
    unittest.main()
