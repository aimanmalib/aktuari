"""Fetch runs (event and basic), the snapshot read back from the store, dry runs, and `kira` on stored data.

A routing stand-in answers by path from a small catalogue; no network. Pages of 3 and info batches of 4 make
pagination and batching visible with a dozen assets.
"""

import contextlib
import io
import json
import math
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path
from unittest import mock

from aktuari import compute, config, fetch, snapshot
from aktuari.cmc import Client
from aktuari.store import Store
from tests.cmc_fake import FAKE_KEY, FakeClock, envelope


def catalogue() -> dict[str, list[dict]]:
    def row(i, **extra):
        return {
            "id": i,
            "symbol": f"S{i}",
            "name": f"Asset {i}",
            "first_historical_data": f"2020-0{1 + i % 9}-01T00:00:00.000Z",
            "last_historical_data": "2026-11-21T00:00:00.000Z",
            "platform": None,
            **extra,
        }

    active = [row(i) for i in range(1, 8)]
    active[1]["first_historical_data"] = None  # birth falls back to info date_added
    active[2]["platform"] = {"id": 1027, "name": "Ethereum", "symbol": "ETH", "slug": "ethereum", "token_address": "x"}
    inactive = [row(i, last_historical_data="2022-05-01T00:00:00.000Z") for i in range(8, 12)]
    return {"active": active, "inactive": inactive, "untracked": [row(12), row(3)]}  # id 3 listed twice


class Routes:
    """Answers map pages, info batches, listings and key info like the API does (credit counts included)."""

    REJECTED_BY_NAME = 9  # a 400 that names the id
    REJECTED_SILENTLY = 10  # a 400 that names no id: the batch is split until the id is alone

    def __init__(self, cfg: dict, lists: dict):
        self.cfg, self.lists, self.paths = cfg, lists, []
        self.credits_today = 0

    def __call__(self, request, timeout):
        url = urllib.parse.urlsplit(request.full_url)
        query = dict(urllib.parse.parse_qsl(url.query))
        path = url.path
        self.paths.append(path)
        api = self.cfg["api"]
        if path == api["map"]["path"]:
            start, limit = int(query["start"]), int(query["limit"])
            return self._reply(self.lists[query["listing_status"]][start - 1 : start - 1 + limit], 1)
        if path == api["listings_latest"]["path"]:
            ranked = [{"id": r["id"], "cmc_rank": n + 1} for n, r in enumerate(self.lists["active"])]
            return self._reply(ranked, 1)
        if path == api["info"]["path"]:
            ids = [int(i) for i in query["id"].split(",")]
            if self.REJECTED_BY_NAME in ids:
                raise self._error(f'Invalid value for "id": "{self.REJECTED_BY_NAME}"')
            if self.REJECTED_SILENTLY in ids:
                raise self._error("Invalid values for id")
            data = {
                str(i): {"id": i, "tags": ["memes"] if i % 2 else [], "date_added": "2019-01-01T00:00:00.000Z"}
                for i in ids
            }
            return self._reply(data, math.ceil(len(ids) / api["credits"]["info_ids_per_credit"]))
        if path == self.cfg["proof"]["key_info_endpoint"]:
            return self._reply({"usage": {"current_day": {"credits_used": self.credits_today}}}, 0)
        raise AssertionError(f"unexpected path {path}")

    def _reply(self, data, credits):
        self.credits_today += credits
        body = json.dumps(envelope(data, credit_count=credits)).encode()
        return contextlib.nullcontext(mock.Mock(status=200, read=lambda: body))

    def _error(self, message):
        body = json.dumps(envelope(None, credit_count=0, error_code=400, error_message=message)).encode()
        return urllib.error.HTTPError("http://x", 400, "Bad Request", {}, io.BytesIO(body))


class FetchTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = config.load()
        self.cfg["api"]["map"]["page_size"] = 3
        self.cfg["api"]["info"]["batch_size"] = 4
        self.cfg["api"]["credits"]["info_ids_per_credit"] = 4
        self.cfg["definitions"]["min_n_per_curve"] = 2
        self.lists = catalogue()
        self.store = Store(self.root / "a.sqlite", self.root / "mentah")
        self.addCleanup(self.store.close)

    def run_fetch(self, mode=fetch.EVENT):
        routes = Routes(self.cfg, self.lists)
        clock = FakeClock()
        client = Client(self.cfg, FAKE_KEY, store=self.store, sleep=clock.sleep, clock=clock.clock, opener=routes)
        previous = snapshot.read(self.store, self.cfg)
        return fetch.Fetcher(client, self.cfg, mode).run(previous), routes


class EventRunTest(FetchTestCase):
    def test_pages_batches_and_receipts(self):
        summary, routes = self.run_fetch()
        api = self.cfg["api"]
        self.assertEqual(routes.paths.count(api["map"]["path"]), 3 + 2 + 1)  # 7 active ids in pages of 3: 3, 3, 1
        self.assertEqual(summary.by_status, {"active": 7, "inactive": 4, "untracked": 2})
        self.assertEqual(sorted(summary.info_skipped), [9, 10])
        self.assertEqual(summary.info_wanted, 12)
        self.assertEqual(summary.info_received, 10)
        self.assertEqual(summary.info_deferred, 0)
        self.assertEqual(summary.calls, len(routes.paths))
        self.assertEqual(len(self.store.receipts()), len(routes.paths))
        self.assertEqual(set(summary.credits_used_today), {"before", "after"})
        self.assertEqual(summary.credits, sum(r.credit_count or 0 for r in self.store.receipts()))

    def test_snapshot_reads_assets_birth_source_status_and_rank(self):
        self.run_fetch()
        snap = snapshot.read(self.store, self.cfg)
        by_id = {a["id"]: a for a in snap.assets}
        self.assertEqual(len(snap.assets), 12)
        self.assertEqual(snap.duplicates, 1)
        self.assertEqual(by_id[3]["status"], "active")  # first status in config order wins
        self.assertEqual(by_id[3]["platform"], {"slug": "ethereum", "name": "Ethereum"})
        self.assertEqual((by_id[2]["birth"], by_id[2]["birth_source"]), ("2019-01-01T00:00:00.000Z", "date_added"))
        self.assertEqual(by_id[1]["birth_source"], "first_historical_data")
        self.assertEqual(by_id[8]["last"], "2022-05-01T00:00:00.000Z")
        self.assertIsNone(by_id[1]["last"])  # only inactive assets have an end date
        self.assertEqual(by_id[1]["tags"], ["memes"])
        self.assertEqual(snap.current[1], {"status": "active", "rank": 1})
        self.assertIsNone(snap.current[12]["rank"])
        self.assertRegex(snap.snapshot_at, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertNotIn(9, snap.info_ids)

    def test_newest_map_run_replaces_the_older_one(self):
        self.run_fetch()
        self.lists["active"] = self.lists["active"][:4]
        self.run_fetch()
        snap = snapshot.read(self.store, self.cfg)
        self.assertEqual(sum(1 for a in snap.assets if a["status"] == "active"), 4)

    def test_empty_store_has_no_snapshot(self):
        self.assertIsNone(snapshot.read(self.store, self.cfg))


class BasicRunTest(FetchTestCase):
    def test_only_new_or_changed_ids_get_info(self):
        self.run_fetch()
        self.lists["active"].append({**self.lists["active"][0], "id": 20, "symbol": "NEW"})
        moved = self.lists["active"].pop(3)  # id 4 becomes inactive
        self.lists["inactive"].append({**moved, "last_historical_data": "2026-11-01T00:00:00.000Z"})
        summary, routes = self.run_fetch(fetch.BASIC)
        # 20 is new, 4 changed status, 9 and 10 still have no info.
        self.assertEqual(summary.info_wanted, 4)
        asked = [p for p in routes.paths if p == self.cfg["api"]["info"]["path"]]
        self.assertGreaterEqual(len(asked), 1)
        self.assertEqual(summary.info_received, 2)

    def test_daily_budget_defers_the_rest(self):
        self.run_fetch()
        self.cfg["refresh"]["basic_daily_credit_budget"] = 0
        summary, _ = self.run_fetch(fetch.BASIC)
        self.assertEqual((summary.info_requested, summary.info_deferred), (0, summary.info_wanted))


class DryRunTest(FetchTestCase):
    def test_plans_from_the_stored_snapshot_without_calls(self):
        self.run_fetch()
        before = len(self.store.receipts())
        summary = fetch.dry_run(self.cfg, fetch.EVENT, snapshot.read(self.store, self.cfg))
        self.assertTrue(summary.dry_run)
        self.assertEqual(len(self.store.receipts()), before)
        self.assertEqual(summary.by_status, {"active": 7, "inactive": 4, "untracked": 1})
        map_calls = 3 + 2 + 1
        self.assertEqual(summary.calls, 2 + map_calls + 1 + math.ceil(12 / 4))
        self.assertEqual(summary.credits, map_calls + 3 + 1)
        self.assertIn("simulated", summary.lines()[0])

    def test_nothing_stored_plans_nothing(self):
        summary = fetch.dry_run(self.cfg, fetch.BASIC, None)
        self.assertEqual((summary.calls, summary.credits), (0, 0))

    def test_map_calls_count_the_closing_short_page(self):
        self.assertEqual([fetch.map_calls_for(n, 3) for n in (0, 2, 3, 7)], [1, 1, 2, 3])


class ComputeTest(FetchTestCase):
    def test_model_and_catalogue_from_the_store(self):
        self.run_fetch()
        document, assets, snap = compute.compute(self.store, self.cfg)
        self.assertEqual(document["source"]["kind"], "store")
        self.assertEqual(document["counts"]["by_status"], {"active": 7, "inactive": 4, "untracked": 1})
        self.assertEqual(len(document["source"]["data_receipts"]), len(snap.receipts))
        self.assertEqual(len(assets["rows"]), 12)
        out = self.root / "out" / "model.json"
        compute.write_json(out, document)
        self.assertEqual(json.loads(out.read_text("utf-8"))["snapshot_at"], snap.snapshot_at)

    def test_empty_store_is_an_error(self):
        with self.assertRaises(compute.ComputeError):
            compute.compute(self.store, self.cfg)


if __name__ == "__main__":
    unittest.main()
