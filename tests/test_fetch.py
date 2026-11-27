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
from datetime import date
from pathlib import Path
from unittest import mock

from aktuari import cli, compute, config, fetch, snapshot
from aktuari.cmc import Client, CMCError
from aktuari.store import Store
from tests.cmc_fake import FAKE_KEY, FakeClock, envelope

TODAY = date(2026, 11, 23)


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
        self.refuse_map_page: tuple[str, int] | None = None  # (listing_status, start) answered with a 400
        self.history_from = "2025-11-22"  # older dates are refused like the Basic plan does

    def __call__(self, request, timeout):
        url = urllib.parse.urlsplit(request.full_url)
        query = dict(urllib.parse.parse_qsl(url.query))
        path = url.path
        self.paths.append(path)
        api = self.cfg["api"]
        if path == api["map"]["path"]:
            start, limit = int(query["start"]), int(query["limit"])
            if self.refuse_map_page == (query["listing_status"], start):
                raise self._error("refused")
            return self._reply(self.lists[query["listing_status"]][start - 1 : start - 1 + limit], 1)
        if path == api["listings_latest"]["path"]:
            ranked = [{"id": r["id"], "cmc_rank": n + 1} for n, r in enumerate(self.lists["active"])]
            return self._reply(ranked, 1)
        if path == api["listings_historical"]["path"]:
            if query["date"] <= self.history_from:
                raise self._error("Your plan allows 12 months of historical access.")
            # Id 11 (inactive today) leads; `last_updated` makes each date's body (and receipt) its own.
            ids = [11] + [r["id"] for r in self.lists["active"]]
            ranked = [{"id": i, "cmc_rank": n + 1, "last_updated": query["date"]} for n, i in enumerate(ids)]
            return self._reply(list(reversed(ranked)), 1)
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
        # The fake answers history like the Basic plan (12 months); the live config may lift the window.
        self.cfg["api"]["listings_historical"]["plan_history_months"] = 12
        self.cfg["api"]["info"]["batch_size"] = 4
        self.cfg["api"]["credits"]["info_ids_per_credit"] = 4
        self.cfg["definitions"]["min_n_per_curve"] = 2
        self.lists = catalogue()
        self.store = Store(self.root / "a.sqlite", self.root / "mentah")
        self.addCleanup(self.store.close)

    def run_fetch(self, mode=fetch.EVENT, refuse_map_page=None):
        routes = Routes(self.cfg, self.lists)
        routes.refuse_map_page = refuse_map_page
        clock = FakeClock()
        client = Client(self.cfg, FAKE_KEY, store=self.store, sleep=clock.sleep, clock=clock.clock, opener=routes)
        previous = snapshot.read(self.store, self.cfg)
        return fetch.Fetcher(client, self.cfg, mode, today=TODAY).run(previous), routes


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

    def test_a_run_that_stopped_half_way_is_not_counted(self):
        self.run_fetch()
        self.lists["inactive"] = self.lists["inactive"][:3] + [{**self.lists["inactive"][0], "id": 99}]
        with self.assertRaises(CMCError):
            self.run_fetch(refuse_map_page=("inactive", 4))
        snap = snapshot.read(self.store, self.cfg)
        self.assertEqual(snap.incomplete, ["inactive"])
        self.assertEqual(sum(1 for a in snap.assets if a["status"] == "inactive"), 4, "the older complete run")
        self.assertNotIn(99, {a["id"] for a in snap.assets})
        with self.assertRaisesRegex(compute.ComputeError, "stopped half way for: inactive"):
            compute.compute(self.store, self.cfg)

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
        summary = fetch.dry_run(self.cfg, fetch.EVENT, snapshot.read(self.store, self.cfg), today=TODAY)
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
        # Inactive share (ADR 0004): assets dated by info `date_added`; the untracked one counted on its own, and the
        # two inactive ids the API refused in `info` (9, 10) have no date, so they are counted as undated.
        share = document["share"]
        self.assertEqual((share["overall"]["n"], share["overall"]["inactive"]), (9, 2))
        self.assertEqual((share["excluded"], share["no_birth"]), ({"untracked": 1}, {"inactive": 2}))
        added = {a["id"]: a["added"] for a in snap.assets}
        self.assertEqual(
            {i for i, day in added.items() if day is None}, {Routes.REJECTED_BY_NAME, Routes.REJECTED_SILENTLY}
        )
        out = self.root / "out" / "model.json"
        compute.write_json(out, document)
        self.assertEqual(json.loads(out.read_text("utf-8"))["snapshot_at"], snap.snapshot_at)

    def test_empty_store_is_an_error(self):
        with self.assertRaises(compute.ComputeError):
            compute.compute(self.store, self.cfg)

    def test_no_asset_on_the_curve_is_an_error_not_a_traceback(self):
        for rows in self.lists.values():
            for row in rows:
                row["first_historical_data"] = None
        self.cfg["definitions"]["birth_fallback_field"] = "not_in_info"
        self.run_fetch()
        with self.assertRaisesRegex(compute.ComputeError, "cannot be computed"):
            compute.compute(self.store, self.cfg)


KEYLESS = Path(__file__).parent / "fixtures" / "keyless"


def keyless_catalogue(copies: int) -> dict[str, list[dict]]:
    """The measured keyless map rows, repeated under fresh ids: `inactive` and `untracked` rows carry no
    first_/last_historical_data (as measured), so birth comes from info `date_added` and no death has an end."""
    lists = {}
    for status in ("active", "inactive", "untracked"):
        rows = json.loads((KEYLESS / f"map_{status}.json").read_text("utf-8"))["data"]
        lists[status] = [{**row, "id": copy * 1_000_000 + row["id"]} for copy in range(copies) for row in rows]
    return lists


class KeylessShapeComputeTest(unittest.TestCase):
    """`kira` on the shape the keyless fixtures show, at the real config's group sizes, finishes cleanly."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = json.loads(config.DEFAULT_PATH.read_text("utf-8"))
        for name in self.cfg["paths"]:
            self.cfg["paths"][name] = str(self.root / name)
        self.config_path = self.root / "aktuari.json"
        self.config_path.write_text(json.dumps(self.cfg), "utf-8")
        self.store = Store(Path(self.cfg["paths"]["database"]), Path(self.cfg["paths"]["raw_dir"]))
        self.addCleanup(self.store.close)
        lists = keyless_catalogue(copies=60)
        self.assertGreaterEqual(len(lists["inactive"]), config.get(self.cfg, "findings.min_n_per_group"))
        self.assertFalse(any(r.get("last_historical_data") for r in lists["inactive"]))
        clock = FakeClock()
        routes = Routes(self.cfg, lists)
        client = Client(self.cfg, FAKE_KEY, store=self.store, sleep=clock.sleep, clock=clock.clock, opener=routes)
        fetch.Fetcher(client, self.cfg, fetch.EVENT).run(None)

    def test_no_events_skips_the_tests_and_says_why(self):
        document, assets, _ = compute.compute(self.store, self.cfg)
        self.assertEqual(document["overall"]["events"], 0)
        self.assertEqual(document["counts"]["no_end"], len(assets["rows"]) // 3)
        self.assertEqual(document["findings"], [])
        self.assertTrue(document["tests_skipped"])
        self.assertTrue(all(s["reason"] for s in document["tests_skipped"]))

    def test_kira_exits_zero(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli.main(["--config", str(self.config_path), "kira"])
        self.assertEqual(code, 0, stderr.getvalue())
        self.assertIn("kira: OK", stdout.getvalue())
        self.assertIn("log-rank tests skipped: no events in any group", stdout.getvalue())
        self.assertTrue(Path(self.cfg["paths"]["model"]).exists())


if __name__ == "__main__":
    unittest.main()
