"""Site model: durations follow the config definitions (PRD K6), and the committed fixture matches a fresh build."""

from __future__ import annotations

import copy
import unittest

from aktuari import config, model
from tools import make_site_fixture

SNAPSHOT = "2026-01-01T00:00:00Z"


def asset(status: str, birth: str | None, last: str | None = None) -> dict:
    return {"id": 1, "status": status, "birth": birth, "birth_source": "test", "last": last}


class DurationsTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load()
        self.per_month = config.get(self.cfg, "site.days_per_month")

    def test_definitions(self):
        assets = [
            asset("active", "2025-01-01"),
            asset("inactive", "2024-01-01", "2024-07-01"),
            asset("untracked", "2024-01-01"),
            asset("active", None),
            asset("inactive", "2024-01-01", None),
        ]
        times, events, counts = model.durations(assets, self.cfg, model.parse_moment(SNAPSHOT))
        self.assertEqual(events, [False, True])
        self.assertAlmostEqual(times[0], 365 / self.per_month)
        self.assertAlmostEqual(times[1], 182 / self.per_month)
        self.assertEqual((counts["excluded"], counts["no_birth"], counts["no_end"], counts["used"]), (1, 1, 1, 2))

    def test_build_shape_and_counts(self):
        assets = [asset("active", "2020-01-01")] * 3 + [asset("inactive", "2020-01-01", "2021-06-01")] * 2
        doc = model.build(assets, [], self.cfg, snapshot_at=SNAPSHOT, source_kind="store", data_receipts=["b", "a"])
        self.assertEqual(model.check(doc), [])
        self.assertEqual(doc["counts"]["assets"], 5)
        self.assertEqual(doc["counts"]["by_status"]["inactive"], 2)
        self.assertEqual((doc["overall"]["n"], doc["overall"]["events"]), (5, 2))
        self.assertEqual(doc["source"]["data_receipts"], ["a", "b"])
        months = [row["months"] for row in doc["overall"]["table"]]
        self.assertEqual(months, config.get(self.cfg, "site.life_table_months"))
        horizons = [row["months"] for row in doc["overall"]["horizons"]]
        self.assertEqual(horizons, config.get(self.cfg, "definitions.horizons_months"))
        rows = {row["months"]: row for row in doc["overall"]["table"]}
        self.assertEqual((rows[12]["survival"], rows[12]["at_risk"]), (1.0, 5))
        self.assertAlmostEqual(rows[18]["survival"], 0.6)
        self.assertEqual(rows[18]["at_risk"], 3)

    def test_unknown_source_kind_is_refused(self):
        with self.assertRaises(ValueError):
            model.build([], [], self.cfg, snapshot_at=SNAPSHOT, source_kind="guess")

    def test_check_reports_shape_problems(self):
        doc = model.build([asset("active", "2020-01-01")], [], self.cfg, snapshot_at=SNAPSHOT, source_kind="store")
        broken = copy.deepcopy(doc)
        broken["schema"] = 99
        del broken["overall"]["median"]
        self.assertTrue(model.check(broken))
        del broken["receipts"]
        self.assertIn("missing key: receipts", model.check(broken))


class FixtureTest(unittest.TestCase):
    def test_committed_fixture_matches_a_fresh_build(self):
        cfg = config.load()
        path = config.ROOT / config.get(cfg, "paths.fixture_model")
        self.assertEqual(path.read_text(encoding="utf-8"), make_site_fixture.render(make_site_fixture.build(cfg)))

    def test_fixture_holds_no_per_asset_rows(self):
        text = (config.ROOT / config.get(config.load(), "paths.fixture_model")).read_text(encoding="utf-8")
        for field in ('"birth"', '"slug"', '"name"', '"last"'):
            self.assertFalse(field in text, f"{field} found in the fixture model")


if __name__ == "__main__":
    unittest.main()
