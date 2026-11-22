"""Recorded proof answers for the offline demo (plan J0): honest labels, the real request, a checked fixture."""

import json
import shutil
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from aktuari import config, proof, recorded
from tests.cmc_fake import FAKE_KEY

ROOT = Path(__file__).resolve().parent.parent


class RecordedTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load()
        self.answers = recorded.load(self.cfg)
        self.receipt = next(
            r
            for r in json.loads((ROOT / self.cfg["proof"]["recorded"]["receipts"]).read_text())
            if r["name"] == self.cfg["proof"]["recorded"]["receipt_name"] and r["file"]
        )

    def test_every_record_in_the_response_gets_an_answer(self):
        data = json.loads((ROOT / self.cfg["proof"]["recorded"]["response"]).read_text())["data"]
        ids = {str(r["id"]) for value in data.values() for r in (value if isinstance(value, list) else [value])}
        self.assertEqual(set(self.answers), ids)
        self.assertGreater(len(ids), 1)

    def test_answer_keeps_the_request_that_was_really_made(self):
        doc = next(iter(self.answers.values()))
        self.assertEqual(doc["request"]["endpoint"], self.receipt["endpoint"])
        self.assertEqual(doc["request"]["params"], self.receipt["params"])
        self.assertNotIn("id", doc["request"]["params"])
        for value in self.receipt["params"].values():
            self.assertIn(value, doc["request"]["curl"])
        self.assertEqual(doc["receipt"]["sha256"], self.receipt["sha256"])
        self.assertEqual(doc["receipt"]["fetched_at"], self.receipt["fetched_at"])
        self.assertEqual(set(doc["excerpt"]), set(self.cfg["proof"]["excerpt_fields"]))

    def test_labelled_cached_recorded_with_age_from_the_receipt(self):
        doc = next(iter(self.answers.values()))
        fetched = config.parse_utc(self.receipt["fetched_at"])
        reply = recorded.answer(doc, now=fetched + timedelta(days=1))
        self.assertEqual((reply["source"], reply["reason"]), ("cached", recorded.RECORDED))
        self.assertEqual(reply["age_seconds"], 86400)

    def test_edited_fixture_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for key in ("response", "receipts"):
                target = root / self.cfg["proof"]["recorded"][key]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / self.cfg["proof"]["recorded"][key], target)
            recorded.load(self.cfg, root=root)  # unchanged copy loads
            response = root / self.cfg["proof"]["recorded"]["response"]
            response.write_text(response.read_text().replace('"Pepe"', '"Pepe!"', 1))
            with self.assertRaises(recorded.RecordedError):
                recorded.load(self.cfg, root=root)

    def test_proof_without_a_key_answers_recorded_ids_only(self):
        p = proof.Proof(self.cfg, None, recordings=self.answers)
        asset_id = next(iter(self.answers))
        status, doc = p.lookup(asset_id, "visitor")
        self.assertEqual((status, doc["source"], doc["reason"]), (200, "cached", recorded.RECORDED))
        status, doc = p.lookup("999999999", "visitor")
        self.assertEqual((status, doc["reason"]), (503, proof.NO_KEY))

    def test_proof_with_a_key_never_uses_the_recording_for_a_refusal(self):
        cfg = config.load()
        cfg["proof"]["global_per_minute"] = 0
        p = proof.Proof(cfg, FAKE_KEY, recordings=self.answers)
        status, doc = p.lookup(next(iter(self.answers)), "visitor")
        self.assertEqual((status, doc["reason"]), (429, proof.RATE_GLOBAL))

    def test_answer_age_uses_now_by_default(self):
        reply = recorded.answer(next(iter(self.answers.values())))
        self.assertLessEqual(
            reply["age_seconds"], int((datetime.now(UTC) - datetime(2026, 1, 1, tzinfo=UTC)).total_seconds())
        )


class DemoConfigTest(unittest.TestCase):
    """demo/run.sh --check asks for one id; it must be in the recording, and the image must be pinned."""

    def setUp(self):
        self.values = {}
        for line in (ROOT / "demo" / "demo.conf").read_text().splitlines():
            if line and not line.startswith("#"):
                name, _, value = line.partition("=")
                self.values[name] = value.strip('"')

    def test_check_id_is_recorded(self):
        self.assertIn(self.values["AKTUARI_DEMO_PROOF_ID"], recorded.load(config.load()))

    def test_image_is_pinned_by_digest(self):
        self.assertRegex(self.values["AKTUARI_DEMO_IMAGE"], r"^python:3\.12[^@]*@sha256:[0-9a-f]{64}$")

    def test_script_is_executable(self):
        self.assertTrue((ROOT / "demo" / "run.sh").stat().st_mode & 0o111)


if __name__ == "__main__":
    unittest.main()
