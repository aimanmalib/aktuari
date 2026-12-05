"""tools/recompute.py (PRD H7): an independent recount from the raw bodies agrees with `aktuari kira`, and says so
when the model, a body or a receipt does not."""

import copy
import gzip
import json
import unittest

from aktuari import compute
from tests.test_fetch import FetchTestCase
from tools import recompute


class RecomputeTest(FetchTestCase):
    def setUp(self):
        super().setUp()
        # Small enough that every group has a share and some pairs become findings, so all of it is compared.
        self.cfg["share"]["min_n_per_group"] = self.cfg["census"]["min_n_per_year"] = 1
        self.cfg["findings"].update(
            min_n_per_group=1, min_diff_points=0, require_non_overlapping_ci=False, fate_min_n=1
        )
        self.cfg["api"]["listings_historical"]["plan_history_months"] = None
        self.run_fetch()
        self.model, _, _ = compute.compute(self.store, self.cfg)
        self.database, self.raw = self.root / "a.sqlite", self.root / "mentah"

    def recount(self, model=None) -> dict:
        return recompute.run(self.cfg, model or self.model, self.database, self.raw)

    def test_the_recount_matches_the_model(self):
        self.assertTrue(self.model["findings"], "the fixture must yield findings so they are compared too")
        summary = self.recount()
        self.assertEqual(summary["differences"], [])
        self.assertEqual(summary["bodies_checked"], len(self.model["source"]["data_receipts"]))
        self.assertGreater(summary["numbers_checked"], 50)

    def test_a_changed_number_in_the_model_is_named(self):
        model = copy.deepcopy(self.model)
        model["share"]["overall"]["inactive"] += 1
        model["findings"][0]["test"]["statistic"] += 0.01
        differences = self.recount(model)["differences"]
        self.assertTrue(any(d.startswith("share.overall.inactive:") for d in differences), differences)
        statistic = f"findings.{model['findings'][0]['id']}.statistic:"
        self.assertTrue(any(d.startswith(statistic) for d in differences), differences)

    def test_the_fate_finding_is_recounted_from_its_listing(self):
        self.assertTrue(self.model["fate_finding"], "the fixture must yield a fate finding so it is compared too")
        self.assertEqual(self.recount()["differences"], [])
        model = copy.deepcopy(self.model)
        model["fate_finding"]["inactive"] += 1
        self.assertIn("fate_finding.inactive", "\n".join(self.recount(model)["differences"]))
        later = self.model["fate"]["rows"][-1]
        model = copy.deepcopy(self.model)
        model["fate_finding"] = {**later, "id": f"fate-{later['date']}", "top": self.model["fate"]["top"]}
        differences = self.recount(model)["differences"]
        self.assertTrue(any(d.startswith("fate_finding.date is the oldest") for d in differences), differences)

    def test_the_census_is_recounted(self):
        self.assertTrue(self.model["census"]["years"], "the fixture must yield census years so they are compared")
        self.assertEqual(self.recount()["differences"], [])
        model = copy.deepcopy(self.model)
        model["census"]["overall"]["by_status"]["untracked"] += 1
        model["census"]["years"][0]["share"] += 0.01
        differences = "\n".join(self.recount(model)["differences"])
        self.assertIn("census.overall.by_status", differences)
        self.assertIn(f"census.{model['census']['years'][0]['year']}.share", differences)
        del model["census"]
        self.assertIn("census: model 'present', recomputed 'missing'", self.recount(model)["differences"])

    def test_a_group_moved_between_keys_is_named(self):
        model = copy.deepcopy(self.model)
        model["share"]["groups"]["chain"][0]["key"] = "renamed"
        differences = self.recount(model)["differences"]
        self.assertTrue(any(d.startswith("share.groups.chain keys") for d in differences), differences)

    def test_a_body_that_no_longer_matches_its_receipt_is_named(self):
        receipt = next(r for r in self.store.receipts(self.cfg["api"]["info"]["path"]) if r.http_status == 200)
        path = self.raw / receipt.raw_path
        body = json.loads(gzip.decompress(path.read_bytes()))
        body["data"] = {}
        path.write_bytes(gzip.compress(json.dumps(body).encode()))
        differences = self.recount()["differences"]
        self.assertIn(f"does not match its receipt sha256 {receipt.sha256[:12]}", "\n".join(differences))

    def test_a_receipt_missing_from_the_database_is_named(self):
        model = copy.deepcopy(self.model)
        model["source"]["data_receipts"].append("f" * 64)
        differences = self.recount(model)["differences"]
        self.assertIn("receipt ffffffffffff named by the model is not in the database", differences)

    def test_a_wrong_database_path_is_an_error_and_creates_nothing(self):
        missing = self.root / "nowhere.sqlite"
        with self.assertRaisesRegex(recompute.InputError, "no database"):
            recompute.run(self.cfg, self.model, missing, self.raw)
        self.assertFalse(missing.exists())

    def test_unfrozen_groups_or_a_sample_model_are_refused(self):
        self.cfg["groups"]["tags"]["frozen"] = False
        with self.assertRaisesRegex(recompute.InputError, "not frozen"):
            self.recount()
        self.cfg["groups"]["tags"]["frozen"] = True
        with self.assertRaisesRegex(recompute.InputError, "source.kind"):
            self.recount({**self.model, "source": {"kind": "synthetic", "data_receipts": []}})

    def test_quarter_keys_by_month(self):
        cfg = self.cfg
        keys = [
            recompute.group_keys({"added": f"2021-{m:02d}-15T00:00:00Z", "tags": set(), "chain": None}, cfg)["quarter"]
            for m in (1, 3, 4, 6, 7, 9, 10, 12)
        ]
        self.assertEqual(keys, ["2021-q1"] * 2 + ["2021-q2"] * 2 + ["2021-q3"] * 2 + ["2021-q4"] * 2)


if __name__ == "__main__":
    unittest.main()
