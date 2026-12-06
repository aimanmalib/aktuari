"""FEEDBACK.md (PRD S6): the shape the API feedback write-up must keep, and that every receipt it cites exists."""

import json
import re
import unittest

from aktuari import config
from aktuari.site.fmt import markdown

FEEDBACK = config.ROOT / "FEEDBACK.md"
# keyless fixture receipts, and the receipts of the first keyed measurement (tools/measure_p0.py --receipts)
RECEIPTS = (
    config.ROOT / "tests" / "fixtures" / "keyless" / "receipts.json",
    config.ROOT / "docs" / "receipts" / "p0-2026-11-23.json",
    config.ROOT / "docs" / "receipts" / "symbol-btc-2026-12-06.json",
)
HEADINGS = ("## What the API made possible", "## Where it got in the way")
SHORT_HASH = re.compile(r"receipts? (`[0-9a-f]{12}`(?:, `[0-9a-f]{12}`)*)")


def _sections(text: str, heading: str) -> dict[str, str]:
    """`### ` sections under one `## ` heading, keyed by their title."""
    part = text.split(heading, 1)[1].split("\n## ", 1)[0]
    chunks = re.split(r"^### ", part, flags=re.M)[1:]
    return {chunk.splitlines()[0]: chunk for chunk in chunks}


class FeedbackFileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = FEEDBACK.read_text(encoding="utf-8")

    def test_has_both_parts(self):
        for heading in HEADINGS:
            self.assertIn(f"\n{heading}\n", self.text)

    def test_every_issue_has_a_curl_reproduction(self):
        issues = _sections(self.text, HEADINGS[1])
        self.assertGreaterEqual(len(issues), 3)
        for title, body in issues.items():
            self.assertRegex(body, r"```sh\n(?:.*\n)*?.*curl ", title)

    def test_cited_receipts_exist(self):
        known = {row["sha256"][:12] for f in RECEIPTS for row in json.loads(f.read_text(encoding="utf-8"))}
        cited = {h.strip("`") for group in SHORT_HASH.findall(self.text) for h in group.split(", ")}
        self.assertTrue(cited)
        self.assertLessEqual(cited, known, sorted(cited - known))

    def test_keyed_commands_read_the_key_from_the_environment(self):
        for line in self.text.splitlines():
            if "X-CMC_PRO_API_KEY" in line:
                self.assertIn('X-CMC_PRO_API_KEY: $CMC_API_KEY"', line)
        self.assertNotRegex(self.text, r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

    def test_map_page_count_matches_the_keyed_receipts(self):
        # Every "N `map` pages" / "(N pages)" claim in FEEDBACK.md and TEST-RESULTS.md
        # must equal the map calls on record.
        keyed = json.loads(RECEIPTS[1].read_text(encoding="utf-8"))
        pages = sum(1 for r in keyed if r["endpoint"].endswith("/cryptocurrency/map"))
        results = (config.ROOT / "docs" / "TEST-RESULTS.md").read_text(encoding="utf-8")
        claims = re.findall(r"(\d+) `map` pages", self.text)
        claims += re.findall(r"`map` credit cost[^\n]*\((\d+) pages\)", results)
        self.assertEqual(len(claims), 2)
        self.assertEqual({int(c) for c in claims}, {pages})

    def test_uses_only_what_the_site_renderer_understands(self):
        # The /maklum-balas page renders this file with the site's small Markdown subset: no tables, no bold.
        self.assertNotRegex(self.text, r"(?m)^\|")
        self.assertNotIn("**", self.text)
        html = markdown(self.text)
        self.assertEqual(html.count("<pre><code>"), self.text.count("```sh"))
        self.assertNotIn("```", html)


if __name__ == "__main__":
    unittest.main()
