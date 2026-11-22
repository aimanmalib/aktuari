"""Kaplan–Meier, Greenwood log-log bands and log-rank against the stored reference results (PRD H2)."""

from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

from aktuari.stats import kaplan_meier, logrank
from tools import make_km_reference

REFERENCE = Path(__file__).parent / "fixtures" / "km_reference.json"
H2_TOLERANCE = 1e-6  # PRD H2: absolute difference from the reference implementation


def _groups(dataset: dict) -> dict[str, tuple[list[float], list[int]]]:
    out: dict[str, tuple[list[float], list[int]]] = {}
    for g, t, e in zip(dataset["groups"], dataset["durations"], dataset["events"], strict=True):
        out.setdefault(g, ([], []))
        out[g][0].append(t)
        out[g][1].append(e)
    return out


class ReferenceTest(unittest.TestCase):
    doc: dict
    max_diff: dict[str, float]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = json.loads(REFERENCE.read_text())
        cls.max_diff = {}

    @classmethod
    def tearDownClass(cls) -> None:
        parts = ", ".join(f"{k} {v:.1e}" for k, v in sorted(cls.max_diff.items()))
        print(f"\nH2 max abs diff vs lifelines {cls.doc['reference']['lifelines']}: {parts}", file=sys.stderr)

    def _close(self, kind: str, ours: float | None, ref: float | None, where: str) -> None:
        if ref is None or ours is None:
            self.assertEqual(ours, ref, where)
            return
        diff = abs(ours - ref)
        self.max_diff[kind] = max(self.max_diff.get(kind, 0.0), diff)
        self.assertLessEqual(diff, H2_TOLERANCE, f"{where}: ours {ours!r}, reference {ref!r}")

    def test_reference_covers_the_edge_cases(self) -> None:
        sets = self.doc["datasets"]
        self.assertGreaterEqual(len(sets), 4)
        self.assertTrue(any(0.0 in d["durations"] for d in sets), "an observation at time 0")
        self.assertTrue(any(d["reference"]["survival"][-1] == 0.0 for d in sets), "a curve that reaches 0")
        self.assertTrue(any(d["reference"].get("logrank", {}).get("df") == 1 for d in sets), "two-group log-rank")
        self.assertTrue(any(d["reference"].get("logrank", {}).get("df", 0) > 1 for d in sets), "k-group log-rank")
        self.assertTrue(any(d["name"].startswith("keyless_") for d in sets), "a set from the keyless API fixture")

    def test_inputs_rebuild_from_the_generator(self) -> None:
        rebuilt = [*make_km_reference.synthetic_sets(), make_km_reference.keyless_set()]
        stored = [{k: d[k] for k in ("name", "groups", "durations", "events")} for d in self.doc["datasets"]]
        self.assertEqual([{k: d[k] for k in ("name", "groups", "durations", "events")} for d in rebuilt], stored)

    def test_curves_bands_and_medians_match(self) -> None:
        conf = self.doc["confidence"]
        for d in self.doc["datasets"]:
            with self.subTest(dataset=d["name"]):
                ref = d["reference"]
                curve = kaplan_meier(d["durations"], d["events"], confidence=conf)
                self.assertEqual(list(curve.times), ref["times"])
                for i, t in enumerate(ref["times"]):
                    self._close("S(t)", curve.survival[i], ref["survival"][i], f"{d['name']} S({t})")
                    self._close("lower", curve.lower[i], ref["lower"][i], f"{d['name']} lower({t})")
                    self._close("upper", curve.upper[i], ref["upper"][i], f"{d['name']} upper({t})")
                med = curve.median()
                for got, key in zip(med, ("median", "median_lower", "median_upper"), strict=True):
                    self._close("median", got, ref[key], f"{d['name']} {key}")
                for h in ref["horizons"]:
                    s, lo, hi = curve.at(h["t"])
                    self._close("S(t)", s, h["survival"], f"{d['name']} S at {h['t']}")
                    self._close("lower", lo, h["lower"], f"{d['name']} lower at {h['t']}")
                    self._close("upper", hi, h["upper"], f"{d['name']} upper at {h['t']}")

    def test_logrank_matches(self) -> None:
        for d in self.doc["datasets"]:
            if "logrank" not in d["reference"]:
                continue
            with self.subTest(dataset=d["name"]):
                ref = d["reference"]["logrank"]
                result = logrank(_groups(d))
                self.assertEqual(result.df, ref["df"])
                self._close("log-rank statistic", result.statistic, ref["statistic"], f"{d['name']} statistic")
                self._close("log-rank p", result.p_value, ref["p_value"], f"{d['name']} p")
                self.assertEqual(sum(result.observed), sum(d["events"]))
                self.assertAlmostEqual(sum(result.expected), sum(result.observed), places=9)


class KaplanMeierTest(unittest.TestCase):
    def test_hand_computed_curve(self) -> None:
        # 5 subjects: events at 1 and 3, censored at 2, event and censoring tied at 4 (event first), censored at 5.
        curve = kaplan_meier([1, 2, 3, 4, 4, 5], [1, 0, 1, 1, 0, 0])
        self.assertEqual(curve.times, (0.0, 1.0, 2.0, 3.0, 4.0, 5.0))
        self.assertEqual(curve.at_risk, (6, 6, 5, 4, 3, 1))
        expected = [1, 5 / 6, 5 / 6, 5 / 6 * 3 / 4, 5 / 6 * 3 / 4 * 2 / 3, 5 / 6 * 3 / 4 * 2 / 3]
        for got, want in zip(curve.survival, expected, strict=True):
            self.assertAlmostEqual(got, want, places=12)
        self.assertAlmostEqual(curve.greenwood[3], 1 / (6 * 5) + 1 / (4 * 3), places=12)
        self.assertEqual((curve.n, curve.n_events), (6, 3))

    def test_bands_bracket_the_curve(self) -> None:
        curve = kaplan_meier([2, 3, 3, 5, 8, 9, 12, 13], [1, 1, 0, 1, 0, 1, 1, 0])
        for s, lo, hi in zip(curve.survival, curve.lower, curve.upper, strict=True):
            self.assertLessEqual(lo, s)
            self.assertLessEqual(s, hi)
        wide = kaplan_meier([2, 3, 3, 5, 8, 9, 12, 13], [1, 1, 0, 1, 0, 1, 1, 0], confidence=0.99)
        self.assertLess(wide.lower[-1], curve.lower[-1])

    def test_all_censored_never_reaches_the_median(self) -> None:
        curve = kaplan_meier([3, 6, 9], [0, 0, 0])
        self.assertEqual(set(curve.survival), {1.0})
        self.assertEqual(curve.median(), (None, None, None))
        self.assertEqual(curve.at(100), (1.0, 1.0, 1.0))

    def test_at_is_a_right_continuous_step(self) -> None:
        curve = kaplan_meier([1, 2], [1, 1])
        self.assertEqual(curve.at(-1)[0], 1.0)
        self.assertEqual(curve.at(0.999)[0], 1.0)
        self.assertEqual(curve.at(1)[0], 0.5)
        self.assertEqual(curve.at(1.5)[0], 0.5)
        self.assertEqual(curve.at(2), (0.0, 0.0, 0.0))

    def test_bad_input(self) -> None:
        with self.assertRaises(ValueError):
            kaplan_meier([], [])
        with self.assertRaises(ValueError):
            kaplan_meier([-1], [1])
        with self.assertRaises(ValueError):
            kaplan_meier([math.nan], [1])
        with self.assertRaises(ValueError):
            kaplan_meier([1, 2], [1])
        with self.assertRaises(ValueError):
            kaplan_meier([1], [1], confidence=1.5)


if __name__ == "__main__":
    unittest.main()
