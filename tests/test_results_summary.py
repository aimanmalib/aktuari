"""The H1-H7 summary in docs/TEST-RESULTS.md quotes the same snapshot as the section it points to."""

import re
import unittest

from aktuari import config

RESULTS = config.ROOT / "docs" / "TEST-RESULTS.md"


def _num(text: str) -> int:
    return int(text.replace(",", ""))


def _section(text: str, heading: str) -> str:
    start = text.index(f"## {heading}")
    end = text.find("\n## ", start + 1)
    return text[start : end if end != -1 else len(text)]


class ResultsSummaryTest(unittest.TestCase):
    def setUp(self):
        self.text = RESULTS.read_text(encoding="utf-8")

    def test_h1_row_matches_the_section_it_cites(self):
        row = re.search(r"(?m)^\| H1 \|.*$", self.text).group(0)
        source = re.search(r"\((F1[a-z]), snapshot ([0-9T:-]+Z)\)", row)
        self.assertIsNotNone(source, "the H1 row must name its section and snapshot")
        section = _section(self.text, source.group(1) + ":")
        self.assertIn(source.group(2), section)

        used, total = map(_num, re.search(r"([\d,]+) of ([\d,]+) \(100 %\)", row).groups())
        counts = re.search(r"active ([\d,]+), inactive ([\d,]+), untracked ([\d,]+)", row).groups()
        mapped = re.search(r"\| `map` \| active ([\d,]+) · inactive ([\d,]+) · untracked ([\d,]+)", section).groups()
        self.assertEqual([_num(c) for c in counts], [_num(c) for c in mapped])

        birth = re.search(r"\| `date_added`[^|]*\| ([\d,]+) of ([\d,]+) active \+ inactive", section).groups()
        self.assertEqual((used, total), tuple(map(_num, birth)))
        self.assertEqual(total, _num(mapped[0]) + _num(mapped[1]))

    def test_every_measure_has_a_section_heading(self):
        headings = "\n".join(line for line in self.text.splitlines() if line.startswith("#"))
        for measure in ("H1", "H2", "H3", "H4", "H5", "H6", "H7"):
            with self.subTest(measure=measure):
                self.assertRegex(headings, rf"\b{measure}\b")


if __name__ == "__main__":
    unittest.main()
