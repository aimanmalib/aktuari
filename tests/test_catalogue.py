"""Asset catalogue (PRD K10, K18): shard keys, row shape, similar assets, and a fresh offline fixture."""

from __future__ import annotations

import json
import sys
import unittest
from datetime import date

from aktuari import catalogue, config, model
from aktuari.site import search_index
from tools import make_site_fixture


def asset(asset_id, birth, status="active", tag="t1", chain=None, symbol="S", last=None, added=...):
    """`added` (the date the share dates an asset by) defaults to `birth`."""
    platform = {"slug": chain, "name": chain} if chain else None
    return {
        "added": birth if added is ... else added,
        "id": asset_id,
        "symbol": symbol,
        "name": f"{symbol} {asset_id}",
        "status": status,
        "birth": birth,
        "birth_source": "first_historical_data",
        "last": last,
        "tags": [tag] if tag else [],
        "platform": platform,
    }


def frozen_cfg() -> dict:
    cfg = config.load()
    cfg["groups"]["tags"].update({"frozen": True, "list": ["t1"]})
    cfg["groups"]["chains"].update({"frozen": True, "list": [{"slug": "c1", "name": "Chain one"}]})
    return cfg


class ShardKeyTest(unittest.TestCase):
    def test_first_character_or_other(self):
        cases = {"btc": "b", "Pepe": "p", " 1inch": "1", "$WIF": "other", "étoile": "other", "": "other"}
        for text, key in cases.items():
            self.assertEqual(catalogue.shard_key(text), key, text)
        self.assertEqual(len(catalogue.shard_keys()), 26 + 10 + 1)


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.cfg = frozen_cfg()

    def document(self, assets):
        snapshot = "2026-11-22T00:00:00Z"
        return catalogue.build(assets, self.cfg, snapshot_at=snapshot, source_kind="store", parse=model.parse_moment)

    def test_rows_hold_only_the_listed_fields_in_id_order(self):
        doc = self.document(
            [asset(2, "2021-02-03T04:05:06.000Z", "inactive", last="2022-01-01T00:00:00Z"), asset(1, None, tag=None)]
        )
        self.assertEqual(catalogue.check(doc), [])
        rows = [dict(zip(doc["fields"], row, strict=True)) for row in doc["rows"]]
        self.assertEqual([r["id"] for r in rows], [1, 2])
        self.assertEqual(
            (rows[1]["birth"], rows[1]["last"], rows[1]["quarter"]), ("2021-02-03", "2022-01-01", "2021-q1")
        )
        self.assertEqual((rows[0]["birth"], rows[0]["quarter"], rows[0]["tag"]), (None, None, "no-tag"))
        self.assertEqual(rows[1]["chain"], "native")

    def test_dated_by_the_share_birth_field_not_the_first_data_point(self):
        # Inactive assets have no first data point (ADR 0004): an asset page must link to the quarter whose share
        # counts the asset, which is the quarter CoinMarketCap added it.
        doc = self.document([asset(1, "2021-03-30T00:00:00Z", added="2021-04-02T10:00:00Z")])
        row = dict(zip(doc["fields"], doc["rows"][0], strict=True))
        self.assertEqual((row["birth"], row["quarter"]), ("2021-04-02", "2021-q2"))
        self.assertEqual(row["birth_source"], config.get(self.cfg, "share.birth_field"))
        doc = self.document([asset(2, "2021-03-30T00:00:00Z", "inactive", added=None)])
        row = dict(zip(doc["fields"], doc["rows"][0], strict=True))
        self.assertEqual((row["birth"], row["birth_source"], row["quarter"]), (None, None, None))

    def test_check_names_shape_problems(self):
        doc = self.document([asset(1, "2021-01-01")])
        self.assertTrue(catalogue.check({**doc, "schema": 99}))
        self.assertTrue(catalogue.check({**doc, "rows": [[1, "S"]]}))

    def test_similar_assets_share_all_groups_and_have_the_nearest_births(self):
        births = ["2021-01-01", "2021-01-05", "2021-01-09", "2021-02-01", "2021-02-02", "2021-03-30"]
        assets = [asset(i + 1, b) for i, b in enumerate(births)]
        assets.append(asset(20, "2021-01-06", "untracked"))  # left out of the shares: never listed as similar
        assets.append(asset(21, "2021-01-06", chain="c1"))  # another chain group
        assets.append(asset(22, "2021-04-01"))  # another quarter
        assets.append(asset(23, None))
        cfg = {**self.cfg, "assets": {**self.cfg["assets"], "similar_count": 3}}
        found = catalogue.Assets(self.document(assets), cfg)
        self.assertEqual([r["id"] for r in found.similar(2)], [1, 3, 4])
        self.assertEqual([r["id"] for r in found.similar(6)], [3, 4, 5])
        self.assertEqual([r["id"] for r in found.similar(20)], [1, 2, 3])
        self.assertEqual(found.similar(21), [])
        self.assertEqual(found.similar(23), [])

    def test_only_assets_with_a_page_are_listed_as_similar(self):
        assets = [asset(1, "2021-01-01"), asset(2, "2021-01-02", "inactive"), asset(3, "2021-01-03")]
        cfg = {**self.cfg, "assets": {**self.cfg["assets"], "page_statuses": ["active"]}}
        found = catalogue.Assets(self.document(assets), cfg)
        self.assertEqual([r["id"] for r in found.paged()], [1, 3])
        self.assertEqual([r["id"] for r in found.similar(1)], [3])

    def test_untracked_assets_are_counted_per_quarter_and_per_similarity_group(self):
        assets = [asset(1, "2021-01-01"), asset(2, "2021-02-01", "inactive")]
        assets += [asset(10, "2021-01-03", "untracked"), asset(11, "2021-03-01", "untracked")]
        assets.append(asset(12, "2021-02-02", "untracked", chain="c1"))  # same quarter, other chain group
        assets.append(asset(13, "2021-05-01", "untracked"))  # another quarter
        assets.append(asset(14, None, "untracked"))  # no date: in no quarter
        found = catalogue.Assets(self.document(assets), self.cfg)
        quarter = found.by_id[1]["quarter"]
        self.assertEqual(found.left_out_in_quarter(quarter), 3)
        self.assertEqual(found.left_out_in_quarter(found.by_id[13]["quarter"]), 1)
        self.assertEqual(found.left_out_in_quarter(None), 0)
        self.assertEqual(found.left_out_like(1), 2)
        self.assertEqual(found.left_out_like(2), 2)
        self.assertEqual(found.left_out_like(12), 1)
        self.assertEqual(found.left_out_like(14), 0)

    def test_search_entries_carry_only_what_the_result_list_shows(self):
        doc = self.document([asset(1, "2021-01-01", symbol="$AB"), asset(2, None, symbol="xy")])
        shards = catalogue.Assets(doc, self.cfg).shards()
        self.assertEqual(shards["other"], [[1, "$AB", "$AB 1", "active", "2021-01-01", "native"]])
        self.assertEqual(shards["x"], [[2, "xy", "xy 2", "active", "", "native"]])
        self.assertEqual(sum(len(rows) for rows in shards.values()), 2)


class FixtureTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load()
        path = config.ROOT / config.get(self.cfg, "paths.fixture_catalogue")
        self.text = path.read_text(encoding="utf-8")

    def test_fixture_is_fresh(self):
        self.assertEqual(self.text, make_site_fixture.render(make_site_fixture.build_catalogue(self.cfg)))

    def test_fixture_matches_the_model_and_is_brute_force_similar(self):
        doc = json.loads(self.text)
        fixture_model = json.loads((config.ROOT / config.get(self.cfg, "paths.fixture_model")).read_text("utf-8"))
        self.assertEqual(len(doc["rows"]), fixture_model["counts"]["assets"])
        found = catalogue.Assets(doc, self.cfg)
        self.assertGreater(sum(1 for r in found.rows if r["symbol"] == make_site_fixture.SHARED_SYMBOL), 1)
        excluded = config.get(self.cfg, "share.excluded_statuses")
        for row in found.rows[:300]:
            if not row["birth"]:
                continue
            group = [
                r
                for r in found.rows
                if r["id"] != row["id"]
                and r["birth"]
                and r["status"] not in excluded
                and (r["quarter"], r["tag"], r["chain"]) == (row["quarter"], row["tag"], row["chain"])
            ]
            born = date.fromisoformat(row["birth"])
            expected = sorted(abs(date.fromisoformat(r["birth"]) - born).days for r in group)[: found.count]
            got = sorted(abs(date.fromisoformat(r["birth"]) - born).days for r in found.similar(row["id"]))
            self.assertEqual(got, expected, row["id"])

    def test_index_shards_are_small(self):
        files = search_index.render(catalogue.Assets(json.loads(self.text), self.cfg))
        sizes = {key: len(text.encode("utf-8")) for key, text in files.items()}
        print(f"\nsearch index: {len(sizes)} shards, largest {max(sizes.values())} bytes", file=sys.stderr)
        self.assertEqual(set(sizes), set(catalogue.shard_keys()))
        self.assertLess(max(sizes.values()), 64 * 1024)
