"""The inner band of the stacked bars: the share of a historical top list still in today's top list (fate chart)."""

import re
import unittest

from aktuari.site import bars

ROWS = [
    {"date": "2014-07-01", "n": 100, "active": 40, "inactive": 50, "untracked": 6, "unknown": 4, "still_top": 6},
    {"date": "2021-01-01", "n": 100, "active": 80, "inactive": 15, "untracked": 3, "unknown": 2, "still_top": 36},
    {"date": "2025-01-01", "n": 100, "active": 90, "inactive": 10, "untracked": 0, "unknown": 0, "still_top": 0},
]


def rects(svg: str, name: str) -> list[dict]:
    found = re.findall(rf'<rect class="{name}" ([^>]*)/>', svg)
    return [{k: float(v) for k, v in re.findall(r'(\w+)="([-\d.]+)"', attrs)} for attrs in found]


class InnerBandTest(unittest.TestCase):
    def test_the_band_width_is_the_share_still_on_top(self):
        for kind, shape in bars.SHAPES.items():
            svg = bars.render(ROWS, kind, "t", "d", "c", inner="still_top")
            bands = rects(svg, "bars-inner still-top")
            self.assertEqual(len(bands), 2, "a row with none still on top draws no band")
            span = shape["width"] - shape["right"] - shape["left"]
            for band, row in zip(bands, ROWS[:2], strict=True):
                self.assertEqual(band["x"], shape["left"])
                self.assertAlmostEqual(band["width"], span * row["still_top"] / row["n"], places=1)

    def test_the_band_sits_inside_the_active_segment(self):
        svg = bars.render(ROWS, "wide", "t", "d", "c", inner="still_top")
        for band, active in zip(rects(svg, "bars-inner still-top"), rects(svg, "bars-active")[:2], strict=True):
            self.assertLessEqual(band["width"], active["width"])
            self.assertGreater(band["y"], active["y"])
            self.assertLess(band["y"] + band["height"], active["y"] + active["height"])

    def test_no_band_without_the_option(self):
        self.assertNotIn("bars-inner", bars.render(ROWS, "wide", "t", "d", "c"))


if __name__ == "__main__":
    unittest.main()
