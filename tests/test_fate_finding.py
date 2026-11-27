"""The fate finding (PRD K9, ADR 0018): one finding from the fate table, by a fixed rule, never on a plan window."""

import copy
import unittest

from aktuari import config, fate


def table(window=None) -> dict:
    snapshots = [
        {"date": "2014-01-01", "ids": [1, 2, 3], "receipt": "a" * 64},
        {"date": "2014-07-01", "ids": [1, 2, 3, 4, 5], "receipt": "b" * 64},
        {"date": "2015-01-01", "ids": [5, 4, 3, 2, 1], "receipt": "c" * 64},
    ]
    current = {
        1: {"status": "active", "rank": 1},
        2: {"status": "inactive", "rank": None},
        3: {"status": "untracked", "rank": None},
        4: {"status": "active", "rank": 400},
    }
    cfg = copy.deepcopy(config.load())
    cfg["api"]["listings_historical"].update(limit=5, plan_history_months=window)
    return fate.table(snapshots, current, cfg)


class FateFindingTest(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(config.load())
        self.cfg["findings"]["fate_min_n"] = 5

    def test_the_oldest_full_list_is_the_finding(self):
        found = fate.finding(table(), self.cfg)
        self.assertEqual(found["id"], "fate-2014-07-01")
        self.assertEqual(
            {k: found[k] for k in ("n", "active", "inactive", "untracked", "unknown", "still_top", "top")},
            {"n": 5, "active": 2, "inactive": 1, "untracked": 1, "unknown": 1, "still_top": 1, "top": 5},
        )
        self.assertEqual(found["receipt"], "b" * 64, "the finding keeps the receipt of its listing")

    def test_a_short_list_is_never_the_finding(self):
        self.cfg["findings"]["fate_min_n"] = 6
        self.assertIsNone(fate.finding(table(), self.cfg))
        self.cfg["findings"]["fate_min_n"] = 3
        self.assertEqual(fate.finding(table(), self.cfg)["date"], "2014-01-01")

    def test_no_finding_on_a_plan_window_or_without_history(self):
        self.assertIsNone(fate.finding(table(window=12), self.cfg), "PRD section 5: a one-year window is no finding")
        self.assertIsNone(fate.finding(None, self.cfg))

    def test_the_rule_is_set_in_config(self):
        self.assertIsInstance(config.get(config.load(), "findings.fate_min_n"), int)


if __name__ == "__main__":
    unittest.main()
