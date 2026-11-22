"""Receipts and the local store: what a receipt records, and that stored bodies match their receipts."""

import gzip
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from aktuari import receipts
from aktuari.store import Store, endpoint_dir

MOMENT = datetime(2026, 11, 22, 15, 4, 5, 123456, tzinfo=UTC)


def body(credit_count=3, error_code=0, error_message=None) -> bytes:
    status = {"credit_count": credit_count, "error_code": error_code, "error_message": error_message}
    return json.dumps({"status": status, "data": []}).encode()


def receipt(raw: bytes, **overrides) -> receipts.Receipt:
    args = dict(
        endpoint="/v1/cryptocurrency/map",
        params={"limit": 5, "listing_status": "inactive"},
        http_status=200,
        body=raw,
        mode="keyed",
        attempt=1,
        fetched_at=MOMENT,
    )
    args.update(overrides)
    return receipts.make(**args)


class ReceiptTest(unittest.TestCase):
    def test_fields_from_status_envelope(self):
        made = receipt(body(credit_count=3))
        self.assertEqual(made.fetched_at, "2026-11-22T15:04:05.123456Z")
        self.assertEqual((made.credit_count, made.error_code, made.error_message), (3, 0, None))
        self.assertEqual(made.params, {"limit": "5", "listing_status": "inactive"})
        self.assertEqual(len(made.sha256), 64)

    def test_string_error_code_and_credit_count_are_read_as_integers(self):
        raw = json.dumps({"status": {"error_code": "0", "credit_count": "1", "error_message": None}}).encode()
        self.assertEqual(receipts.parse_status(raw), (1, 0, None))

    def test_non_json_body_still_gets_a_receipt(self):
        made = receipt(b"<html>gateway</html>", http_status=502)
        self.assertEqual((made.http_status, made.credit_count, made.error_code), (502, None, None))

    def test_secret_parameters_and_values_are_dropped(self):
        cleaned = receipts.clean_params({"CMC_PRO_API_KEY": "s3cret", "q": "x-s3cret-y", "id": 1}, "s3cret")
        self.assertEqual(cleaned, {"id": "1", "q": receipts.REDACTED})


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_save_writes_gzip_raw_and_row_and_round_trips(self):
        raw = body()
        with Store(self.root / "db" / "a.sqlite", self.root / "mentah") as store:
            saved = store.save(receipt(raw), raw)
            again = store.save(receipt(raw), raw)  # same second: distinct file, no overwrite
            self.assertTrue(saved.raw_path.startswith("v1_cryptocurrency_map/20261122T"))
            self.assertNotEqual(saved.raw_path, again.raw_path)
            self.assertEqual(gzip.decompress((self.root / "mentah" / saved.raw_path).read_bytes()), raw)
            self.assertEqual(store.receipts("/v1/cryptocurrency/map"), [saved, again])
            self.assertEqual(store.receipts("/v1/key/info"), [])
            self.assertEqual(store.read_raw(saved), raw)

    def test_tampered_raw_body_is_detected(self):
        raw = body()
        with Store(self.root / "a.sqlite", self.root / "mentah") as store:
            saved = store.save(receipt(raw), raw)
            (self.root / "mentah" / saved.raw_path).write_bytes(gzip.compress(body(credit_count=99)))
            with self.assertRaises(ValueError):
                store.read_raw(saved)

    def test_endpoint_dir(self):
        self.assertEqual(endpoint_dir("/v2/cryptocurrency/info"), "v2_cryptocurrency_info")


if __name__ == "__main__":
    unittest.main()
