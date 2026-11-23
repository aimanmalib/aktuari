"""`tools/measure_p0.py`: counts per status, date-field coverage, info sample, history access, all as receipts."""

import contextlib
import io
import json
import os
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from aktuari import config
from aktuari.cmc import Client
from aktuari.store import Store
from tests.cmc_fake import FAKE_KEY, FakeClock
from tests.test_fetch import Routes, catalogue
from tools import measure_p0

PLAN_ERROR = "Your plan allows 12 months of historical access."


class P0Routes(Routes):
    """The fetch stand-in, plus a history endpoint that refuses 2014 the way a 12-month plan does."""

    def __call__(self, request, timeout):
        if urllib.parse.urlsplit(request.full_url).path == measure_p0.HISTORICAL:
            self.paths.append(measure_p0.HISTORICAL)
            raise self._error(PLAN_ERROR)
        return super().__call__(request, timeout)


class MeasureP0Test(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = config.load()
        self.cfg["api"]["map"]["page_size"] = 3
        self.cfg["api"]["info"]["batch_size"] = 2
        self.lists = catalogue()
        # ids the stand-in refuses in info batches are left out: this tool samples, it does not retry
        self.lists["inactive"] = [
            r for r in self.lists["inactive"] if r["id"] not in (Routes.REJECTED_BY_NAME, Routes.REJECTED_SILENTLY)
        ]
        for row in self.lists["inactive"]:
            row["last_historical_data"] = None  # what the keyed map returned for inactive assets
        self.routes = P0Routes(self.cfg, self.lists)
        clock = FakeClock()
        store = Store(Path(tmp.name) / "p0.sqlite", Path(tmp.name) / "mentah")
        self.addCleanup(store.close)
        self.client = Client(self.cfg, FAKE_KEY, store=store, sleep=clock.sleep, clock=clock.clock, opener=self.routes)

    def test_counts_dates_sample_and_history(self):
        result = measure_p0.measure(self.client, self.cfg)
        self.assertEqual(
            {s: v["count"] for s, v in result["map"].items()}, {"active": 7, "inactive": 2, "untracked": 2}
        )
        self.assertEqual(result["map"]["active"]["with_first_historical_data"], 6)
        self.assertEqual(result["map"]["inactive"]["with_last_historical_data"], 0)
        self.assertEqual(result["info_sample"]["active"]["asked"], 2)
        self.assertEqual(result["info_sample"]["active"]["with_date_added"], 2)
        self.assertEqual(result["listings_historical_2014"], {"readable": False, "http_status": 400, "error_code": 400})
        # active 7 rows = pages of 3, 3, 1; inactive 2 and untracked 2 = one page each; three info samples; history;
        # key info before and after. The stand-in charges 1 credit per map page and per info batch.
        self.assertEqual(self.routes.paths.count(self.cfg["api"]["map"]["path"]), 5)
        self.assertEqual(result["calls"], 5 + 3 + 1 + 2)
        self.assertEqual(result["credits_used"], 5 + 3)
        self.assertEqual(len(self.client.store.receipts()), result["calls"])

    def test_public_receipts_drop_the_local_path(self):
        measure_p0.measure(self.client, self.cfg)
        rows = measure_p0.public_receipts(self.client.store.receipts())
        self.assertTrue(rows)
        self.assertTrue(all("raw_path" not in r and len(r["sha256"]) == 64 for r in rows))
        self.assertNotIn(FAKE_KEY, json.dumps(rows))

    def test_spread_is_even_and_keeps_short_lists(self):
        self.assertEqual(measure_p0.spread([5, 1, 3], 10), [1, 3, 5])
        self.assertEqual(measure_p0.spread(list(range(10)), 5), [0, 2, 4, 6, 8])

    def test_no_key_exits_2_before_opening_a_store(self):
        key_env = self.cfg["api"]["key_env"]
        with (
            mock.patch.dict(os.environ, {key_env: " "}),
            mock.patch.object(measure_p0, "Store") as store,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(measure_p0.main(["--out", "data/never.json"]), 2)
        store.assert_not_called()


if __name__ == "__main__":
    unittest.main()
