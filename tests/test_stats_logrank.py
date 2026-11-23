"""Chi-squared tail probability and log-rank behaviour that the reference fixture does not cover."""

from __future__ import annotations

import math
import unittest

from aktuari.stats import LogRankUndefined, chi2_sf, logrank


class ChiSquaredTest(unittest.TestCase):
    def test_closed_forms(self) -> None:
        # df 1: erfc(sqrt(x/2)); df 2: exp(-x/2); df 4: exp(-x/2)(1 + x/2). Both series and fraction branches.
        for x in (0.01, 0.5, 1.0, 2.5, 3.841458820694124, 7.0, 15.0, 40.0, 120.0):
            with self.subTest(x=x):
                self.assertAlmostEqual(chi2_sf(x, 1), math.erfc(math.sqrt(x / 2)), delta=1e-12)
                self.assertAlmostEqual(chi2_sf(x, 2), math.exp(-x / 2), delta=1e-12)
                self.assertAlmostEqual(chi2_sf(x, 4), math.exp(-x / 2) * (1 + x / 2), delta=1e-12)

    def test_critical_values(self) -> None:
        self.assertAlmostEqual(chi2_sf(3.841458820694124, 1), 0.05, places=12)
        self.assertAlmostEqual(chi2_sf(7.814727903251178, 3), 0.05, places=12)
        self.assertAlmostEqual(chi2_sf(19.67513757268249, 11), 0.05, places=12)

    def test_edges(self) -> None:
        self.assertEqual(chi2_sf(0, 3), 1.0)
        self.assertEqual(chi2_sf(-2, 3), 1.0)
        self.assertGreaterEqual(chi2_sf(2000, 1), 0.0)
        with self.assertRaises(ValueError):
            chi2_sf(1.0, 0)


class LogRankTest(unittest.TestCase):
    def test_identical_groups_give_zero(self) -> None:
        data = ([1, 2, 3, 4, 5], [1, 0, 1, 1, 0])
        result = logrank({"a": data, "b": data})
        self.assertAlmostEqual(result.statistic, 0.0, places=12)
        self.assertAlmostEqual(result.p_value, 1.0, places=12)
        self.assertEqual(result.groups, ("a", "b"))

    def test_hand_computed_two_groups(self) -> None:
        # a dies at 1, b dies at 2. At t=1: n=2, d=1, E_a = 1/2, var = 1/4. At t=2 only b is at risk: no information.
        result = logrank({"a": ([1], [1]), "b": ([2], [1])})
        self.assertEqual(result.observed, (1, 1))
        self.assertAlmostEqual(result.expected[0], 0.5)
        self.assertAlmostEqual(result.statistic, (1 - 0.5) ** 2 / 0.25)
        self.assertEqual(result.df, 1)

    def test_bad_input(self) -> None:
        with self.assertRaises(ValueError):
            logrank({"only": ([1, 2], [1, 1])})
        with self.assertRaises(ValueError):
            logrank({"a": ([1], [1]), "b": ([], [])})
        with self.assertRaises(LogRankUndefined):
            logrank({"a": ([5, 6], [1, 1]), "b": ([1], [0]), "c": ([7], [0])})  # b leaves before any event

    def test_no_events_is_undefined(self) -> None:
        with self.assertRaisesRegex(LogRankUndefined, "no events"):
            logrank({"a": ([1, 2, 3], [0, 0, 0]), "b": ([4, 5], [0, 0])})


if __name__ == "__main__":
    unittest.main()
