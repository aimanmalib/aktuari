"""Share charts (ADR 0004): one column per calendar quarter with gaps kept, no share drawn for a small group, the
whole catalogue as a reference line, and one group singled out on its own page."""

from __future__ import annotations

import re
import unittest

from aktuari.site import sharechart

WORDS = {
    "title": "T",
    "desc": "D",
    "mark": "{label}: {share} ({ci}) n {n}",
    "too_few": "{label}: n {n}",
    "few": "n {n}",
    "overall": "all {share}",
    "strip": "Added",
}


def row(key, n, inactive, share=None, lower=None, upper=None, label=None):
    return {
        "key": key,
        "label": label or key,
        "n": n,
        "inactive": inactive,
        "share": share,
        "lower": lower,
        "upper": upper,
    }


QUARTERS = [
    row("2013-q4", 30, 20),
    row("2014-q1", 200, 180, 0.9, 0.85, 0.94),
    row("2015-q2", 150, 15, 0.1, 0.06, 0.16),
]


class TimelineTest(unittest.TestCase):
    def test_quarter_index_counts_quarters(self):
        self.assertEqual(sharechart.quarter_index("2015-q1") - sharechart.quarter_index("2014-q4"), 1)
        self.assertEqual(sharechart.quarter_index("2015-q2") - sharechart.quarter_index("2013-q4"), 6)

    def test_gaps_between_quarters_are_kept(self):
        svg = sharechart.timeline(QUARTERS, "wide", WORDS, "c", 0.5, 1)
        xs = [float(x) for x in re.findall(r'<rect class="share-n[^"]*" x="([0-9.]+)"', svg)]
        self.assertEqual(len(xs), 3)
        step = xs[1] - xs[0]
        self.assertAlmostEqual(xs[2] - xs[1], 5 * step, places=1)

    def test_a_small_group_gets_a_count_but_no_dot(self):
        svg = sharechart.timeline(QUARTERS, "narrow", WORDS, "c", 0.5, 2)
        self.assertEqual(svg.count('class="share-dot"'), 2)
        self.assertEqual(svg.count('class="share-n is-few"'), 1)
        self.assertIn("<title>2013-q4: n 30</title>", svg)
        self.assertIn("<title>2014-q1: 90.0% (85.0–94.0%) n 200</title>", svg)

    def test_reference_line_and_years(self):
        svg = sharechart.timeline(QUARTERS, "wide", WORDS, "c", 0.25, 1)
        self.assertIn('class="share-ref"', svg)
        self.assertIn(">all 25.0%</text>", svg)
        self.assertEqual(re.findall(r'text-anchor="middle">(\d{4})</text>', svg), ["2014", "2015"])
        self.assertNotIn('class="share-ref"', sharechart.timeline(QUARTERS, "wide", WORDS, "c", None, 1))

    def test_strip_title_clears_the_year_labels(self):
        for kind, font in sharechart.FONT.items():
            svg = sharechart.timeline(QUARTERS, kind, WORDS, "c", 0.5, 1)
            year = max(float(y) for y in re.findall(r'y="([0-9.]+)" text-anchor="middle">\d{4}</text>', svg))
            title = float(re.search(r'<text class="share-note" x="[0-9.]+" y="([0-9.]+)">Added</text>', svg).group(1))
            # the strip title's cap height must start below the year labels' descenders
            self.assertGreater(title - font, year + font * 0.3, kind)

    def test_highlight_marks_one_group_and_mutes_the_rest(self):
        svg = sharechart.timeline(QUARTERS, "wide", WORDS, "c", 0.5, 1, highlight="2014-q1")
        self.assertEqual(svg.count('class="share-mark is-here"'), 1)
        self.assertEqual(svg.count('class="share-mark is-muted"'), 2)
        self.assertNotIn("is-here", sharechart.timeline(QUARTERS, "wide", WORDS, "c", 0.5, 1))


class LadderTest(unittest.TestCase):
    ROWS = [row("a", 500, 50, 0.1, 0.08, 0.13, "A tag"), row("b", 40, 4)]

    def test_rows_dots_and_counts(self):
        for kind in sharechart.LADDER:
            svg = sharechart.ladder(self.ROWS, kind, WORDS, "l", 0.2)
            self.assertEqual(svg.count('class="share-dot"'), 1, kind)
            self.assertIn(">n 40</text>", svg)
            self.assertIn(">A tag</text>", svg)
            height = float(re.search(r'viewBox="0 0 \d+ ([0-9.]+)"', svg).group(1))
            ys = [float(y) for y in re.findall(r'<text[^>]* y="([0-9.]+)"', svg)]
            self.assertLess(max(ys), height, kind)

    def test_dot_sits_at_its_share(self):
        svg = sharechart.ladder(self.ROWS, "wide", WORDS, "l", None)
        shape = sharechart.LADDER["wide"]
        x0, x1 = shape["left"], shape["width"] - shape["right"]
        cx = float(re.search(r'class="share-dot" cx="([0-9.]+)"', svg).group(1))
        self.assertAlmostEqual(cx, x0 + (x1 - x0) * 0.1, places=1)


if __name__ == "__main__":
    unittest.main()
