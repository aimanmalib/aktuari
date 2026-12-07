"""Life table from the monthly rankings (ADR 0031): entry, exit only after three missing snapshots, gaps, the first
snapshot, Kaplan-Meier against the reference fixture, chain comparisons within an entry year, the status split, and
reusing the spells when the stored bodies are unchanged. No network: pages are written straight into a store."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from aktuari import compute, config, lifetable, lifetable_compare, rankings
from aktuari.receipts import Receipt
from aktuari.store import Store

ROOT = Path(__file__).resolve().parents[1]


def small_config(first="2020-01-01", last="2020-12-01") -> dict:
    cfg = config.load()
    cfg["api"]["rankings"].update({"first_date": first, "last_date": last})
    return cfg


def catalogue(rows: list[tuple[int, str, str]]) -> dict:
    """A catalogue document with (id, status, chain) rows; other fields empty."""
    fields = ["id", "symbol", "name", "status", "birth", "birth_source", "last", "quarter", "tag", "chain"]
    return {"fields": fields, "rows": [[i, "X", f"A{i}", s, None, None, None, None, None, c] for i, s, c in rows]}


def save_page(store: Store, cfg: dict, day: str, ids: list[int], *, start=1, at="2026-12-06T13:00:00Z", status=200):
    api = cfg["api"]["rankings"]
    body = json.dumps(
        {
            "status": {"error_code": 0},
            "data": [{"id": i, "cmc_rank": n + start, "last_updated": day} for n, i in enumerate(ids)],
        }
    ).encode()
    import hashlib

    receipt = Receipt(
        endpoint=api["path"],
        params={"date": day, "limit": str(api["limit"]), "start": str(start)},
        fetched_at=at,
        http_status=status,
        credit_count=1,
        error_code=None,
        error_message=None,
        sha256=hashlib.sha256(body).hexdigest(),
        bytes=len(body),
        mode="keyed",
        attempt=1,
    )
    store.save(receipt, body)


class Exit(unittest.TestCase):
    def setUp(self):
        self.cfg = small_config()

    def spell(self, months: list[int]) -> lifetable.Spell:
        return lifetable.spells({7: set(months)})[0]

    def test_exit_needs_three_missing_snapshots(self):
        last = 11
        # Missing from the last three snapshots (9, 10, 11): no longer ranked, exit after month 8.
        self.assertEqual(lifetable.outcome(self.spell([2, 3, 4, 5, 6, 7, 8]), last, self.cfg), (7, True))
        # Missing from only the last two: still ranked, censored at the last snapshot.
        self.assertEqual(lifetable.outcome(self.spell([2, 3, 9]), last, self.cfg), (10, False))
        self.assertEqual(lifetable.outcome(self.spell([5, 11]), last, self.cfg), (7, False))

    def test_gap_is_ignored_and_measured(self):
        spell = self.spell([1, 2, 9, 10])
        self.assertEqual((spell.first, spell.last, spell.ranked, spell.gap), (1, 10, 4, 6))
        self.assertEqual(lifetable.outcome(spell, 11, self.cfg), (11, False))

    def test_first_snapshot_left_out_and_counted(self):
        spells = lifetable.spells({1: {0, 1}, 2: {1, 2}, 3: {4}})
        dates = rankings.month_dates(self.cfg)
        doc = lifetable.build(spells, dates, catalogue([(1, "active", "native")]), self.cfg, source=[])
        self.assertEqual(doc["counts"]["first_snapshot"], 1)
        self.assertEqual(doc["counts"]["on_curve"], 2)
        self.assertEqual(doc["counts"]["exited"], 2)
        self.assertEqual(doc["counts"]["not_in_catalogue"], 2)
        self.assertEqual(lifetable.check(doc), [])


class AgainstReference(unittest.TestCase):
    """The per-1,000 figures are the shared Kaplan-Meier code: equal to the lifelines reference within 1e-6."""

    def test_weibull_fixture(self):
        cfg = config.load()
        data = next(
            d
            for d in json.loads((ROOT / "tests/fixtures/km_reference.json").read_text())["datasets"]
            if d["name"] == "weibull_four_groups"
        )
        durations, events = [int(t) for t in data["durations"]], [bool(e) for e in data["events"]]
        ref = data["reference"]
        summary = lifetable.cohort(durations, events, cfg)
        self.assertTrue(summary["horizons"])
        for row in summary["horizons"]:
            i = max(k for k, t in enumerate(ref["times"]) if t <= row["months"])
            self.assertAlmostEqual(row["s"], ref["survival"][i], delta=1e-6)
            self.assertEqual(row["per"], round(ref["survival"][i] * 1000))
            self.assertEqual(row["lo"], round(ref["lower"][i] * 1000))
            self.assertEqual(row["hi"], round(ref["upper"][i] * 1000))
        self.assertEqual(summary["median"]["months"], ref["median"])


class Compare(unittest.TestCase):
    def test_finding_needs_every_rule(self):
        cfg = config.load()
        cfg["life_table"]["compare"].update({"min_n": 20, "months": 6})
        cfg["life_table"]["min_at_risk"] = 5
        dates = [f"2020-{m:02d}-01" for m in range(1, 13)] + [f"2021-{m:02d}-01" for m in range(1, 13)]
        used, outcomes, rows = [], [], []
        # Chain "ethereum": 30 assets, all still ranked. Chain "bnb": 30 assets, all gone after 3 months.
        for i in range(30):
            used.append(lifetable.Spell(100 + i, 1, 23, 23, 0))
            outcomes.append((23, False))
            rows.append((100 + i, "active", "ethereum"))
            used.append(lifetable.Spell(200 + i, 1, 3, 3, 0))
            outcomes.append((3, True))
            rows.append((200 + i, "untracked", "bnb"))
        # "other" is a mixture: never compared; "solana" is below min_n.
        for i in range(30):
            used.append(lifetable.Spell(300 + i, 1, 2, 2, 0))
            outcomes.append((2, True))
            rows.append((300 + i, "untracked", "other"))
        for i in range(5):
            used.append(lifetable.Spell(400 + i, 1, 2, 2, 0))
            outcomes.append((2, True))
            rows.append((400 + i, "untracked", "solana"))
        result = lifetable_compare.compare(used, outcomes, dates, catalogue(rows), cfg)
        self.assertEqual(len(result["tested"]), 1)
        pair = result["tested"][0]
        self.assertEqual({pair["a"]["group"], pair["b"]["group"]}, {"ethereum", "bnb"})
        self.assertTrue(pair["finding"])
        self.assertEqual(pair["gap_points"], 100.0)
        # A gap below the threshold is reported but is not a finding.
        cfg["life_table"]["compare"]["min_gap_points"] = 101
        self.assertEqual(lifetable_compare.compare(used, outcomes, dates, catalogue(rows), cfg)["findings"], [])

    def test_too_young_to_compare(self):
        cfg = config.load()
        cfg["life_table"]["compare"].update({"min_n": 20, "months": 24})
        dates = [f"2020-{m:02d}-01" for m in range(1, 13)]
        used = [lifetable.Spell(i, 1, 11, 11, 0) for i in range(60)]
        outcomes = [(11, False)] * 60
        rows = [(i, "active", "ethereum" if i % 2 else "bnb") for i in range(60)]
        self.assertEqual(lifetable_compare.compare(used, outcomes, dates, catalogue(rows), cfg)["tested"], [])


class FromStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = small_config()
        root = Path(self.tmp.name)
        self.cfg["paths"].update(
            {
                "rankings_database": str(root / "r.sqlite"),
                "rankings_raw_dir": str(root / "raw"),
                "life_table": str(root / "lifetable.json"),
            }
        )
        self.store = Store(root / "r.sqlite", root / "raw")
        self.addCleanup(self.store.close)
        for m, day in enumerate(rankings.month_dates(self.cfg)):
            ids = [1] + ([2] if m <= 4 else []) + ([3] if m >= 6 else [])
            save_page(self.store, self.cfg, day, ids)
        # An older answer for the same page is ignored: only the newest stored page per (date, start) counts.
        save_page(self.store, self.cfg, "2020-03-01", [1, 2, 99], at="2026-12-01T00:00:00Z")
        self.catalogue = catalogue(
            [(1, "active", "native"), (2, "untracked", "bnb"), (4, "untracked", "bnb"), (3, "inactive", "ethereum")]
        )

    def test_spells_and_status_split(self):
        doc = lifetable.compute(self.store, self.catalogue, self.cfg)
        assets = {row[0]: row for row in doc["assets"]}
        self.assertEqual(sorted(assets), [1, 2, 3])
        self.assertEqual(assets[2], [2, 0, 4, 5, 0])
        self.assertEqual(doc["status"]["untracked"], {"listed": 2, "ever": 1, "never": 1})
        self.assertEqual(doc["counts"]["first_snapshot"], 2)
        self.assertEqual(doc["counts"]["on_curve"], 1)
        self.assertEqual(doc["counts"]["ranked_now"], 2)
        self.assertEqual(len(doc["source"]["receipts"]), 12)

    def test_source_keeps_the_receipt_of_every_page_read(self):
        """The receipts page lists the life table's calls from the document: one per page read, the newest answer."""
        doc = lifetable.compute(self.store, self.catalogue, self.cfg)
        calls = doc["source"]["calls"]
        self.assertEqual(sorted(c["sha256"] for c in calls), doc["source"]["receipts"])
        self.assertEqual(set(calls[0]), {"fetched_at", "params", "http_status", "credit_count", "mode", "sha256"})
        march = [c for c in calls if c["params"]["date"] == "2020-03-01"]
        self.assertEqual([c["fetched_at"] for c in march], ["2026-12-06T13:00:00Z"])
        self.assertTrue(all(str(c["params"]["limit"]) == str(self.cfg["api"]["rankings"]["limit"]) for c in calls))

    def test_reuses_spells_only_for_the_same_bodies(self):
        first = lifetable.compute(self.store, self.catalogue, self.cfg)
        with mock.patch.object(lifetable, "ranked_months", side_effect=AssertionError("read again")):
            again = lifetable.compute(self.store, self.catalogue, self.cfg, first)
        self.assertEqual(again["assets"], first["assets"])
        save_page(self.store, self.cfg, "2020-12-01", [1, 3, 5], at="2026-12-07T00:00:00Z")
        changed = lifetable.compute(self.store, self.catalogue, self.cfg, first)
        self.assertIn(5, [row[0] for row in changed["assets"]])

    def test_missing_date_refused(self):
        cfg = small_config(last="2021-01-01")
        cfg["paths"] = self.cfg["paths"]
        with self.assertRaises(ValueError):
            lifetable.compute(self.store, self.catalogue, cfg)

    def test_kira_keeps_going_without_the_store(self):
        self.cfg["paths"]["rankings_database"] = str(Path(self.tmp.name) / "absent.sqlite")
        table, message = compute.life_table(self.cfg, self.catalogue, Path)
        self.assertIsNone(table)
        self.assertIn("no rankings store", message)
        self.assertFalse(Path(self.cfg["paths"]["rankings_database"]).exists())

    def test_kira_writes_the_table(self):
        self.store.close()
        table, message = compute.life_table(self.cfg, self.catalogue, Path)
        self.assertIsNotNone(table, message)
        self.assertTrue(Path(self.cfg["paths"]["life_table"]).exists())

    def test_recompute_agrees_and_catches_a_change(self):
        from tools import recompute_lifetable

        self.cfg["life_table"]["exclude_first_snapshot"] = False
        self.cfg["life_table"]["min_cohort"] = 1
        self.cfg["life_table"]["min_at_risk"] = 1
        table = lifetable.compute(self.store, self.catalogue, self.cfg)
        root = Path(self.tmp.name)
        args = (self.cfg, table, self.catalogue, root / "r.sqlite", root / "raw")
        summary = recompute_lifetable.run(*args)
        self.assertEqual(summary["differences"], [])
        self.assertGreater(summary["numbers_checked"], 10)
        table["all"]["horizons"][0]["per"] += 1
        self.assertEqual(len(recompute_lifetable.run(*args)["differences"]), 1)


if __name__ == "__main__":
    unittest.main()
