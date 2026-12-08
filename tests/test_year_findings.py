"""Findings within one year added, the derivatives chain group and shared symbols (ADR 0029)."""

from __future__ import annotations

import copy
import unittest

from aktuari import config, model, symbols, year_findings
from aktuari.catalogue import Assets
from aktuari.cohorts import Grouper

CHAINS = [{"slug": "ethereum", "name": "Ethereum"}, {"slug": "bnb", "name": "BNB"}]


def cfg_for(**findings) -> dict:
    cfg = copy.deepcopy(config.load())
    cfg["findings"].update(findings)
    return cfg


def grouper(cfg: dict) -> Grouper:
    return Grouper(cfg, ["memes"], CHAINS, model.parse_moment)


def batch(year: int, chain: str | None, active: int, other: int, status: str = "untracked", name: str = "x") -> list:
    """`active` active and `other` assets of `status`, added in `year` on `chain` (None = no platform)."""
    platform = {"slug": chain, "name": chain} if chain else None
    rows = [("active", active), (status, other)]
    return [
        {"status": s, "birth": f"{year}-03-01", "platform": platform, "tags": [], "name": name, "symbol": "X"}
        for s, count in rows
        for _ in range(count)
    ]


class DerivativesGroupTest(unittest.TestCase):
    def test_no_platform_and_a_derivatives_name_is_its_own_group(self):
        cfg = config.load()
        g = grouper(cfg)
        native, deriv = cfg["groups"]["chains"]["native_key"], cfg["groups"]["chains"]["derivatives_key"]
        self.assertEqual(g.keys({"name": "Crude Oil Futures (Derivatives)", "platform": None})["chain"], deriv)
        self.assertEqual(g.keys({"name": "Bitcoin", "platform": None})["chain"], native)
        # A token whose name ends the same way keeps its platform group.
        on_eth = {"name": "Thing (Derivatives)", "platform": {"slug": "ethereum", "name": "Ethereum"}}
        self.assertEqual(g.keys(on_eth)["chain"], "ethereum")
        self.assertEqual(g.order("chain", {deriv, native, "other"}), [native, deriv, "other"])
        self.assertIsNone(g.label("chain", deriv))


class YearRuleTest(unittest.TestCase):
    def setUp(self):
        self.cfg = cfg_for(min_n_per_group=500, min_diff_points=10, max_per_group=1, max_count=5)

    def section(self, assets: list, year: int = 2026) -> dict:
        return year_findings.build(assets, self.cfg, grouper(self.cfg), year, [])

    def test_the_juror_example_passes_and_untracked_count_in_the_total(self):
        # 2022: Ethereum 169 of 1,189 active (14.2%) against no platform 20 of 505 (4.0%).
        assets = batch(2022, "ethereum", 169, 1020) + batch(2022, None, 20, 485)
        found = self.section(assets)["findings"]
        self.assertEqual([f["id"] for f in found], ["2022-chain-ethereum-vs-native"])
        a, b = found[0]["groups"]
        self.assertEqual((a["active"], a["n"], b["active"], b["n"]), (169, 1189, 20, 505))
        self.assertEqual(found[0]["diff_points"], 10.25)

    def test_the_gap_is_counted_from_the_counts_not_the_rounded_shares(self):
        # Live snapshot of 2026-12-07: 167 of 1,189 against 20 of 505 is 10.085 points. The shares rounded to 6
        # decimals give 10.08; the recount from the raw responses gives 10.09 and must agree with the model.
        assets = batch(2022, "ethereum", 167, 1022) + batch(2022, None, 20, 485)
        found = self.section(assets)["findings"]
        self.assertEqual([f["id"] for f in found], ["2022-chain-ethereum-vs-native"])
        self.assertEqual(found[0]["diff_points"], 10.09)

    def test_a_gap_under_the_threshold_is_not_a_finding(self):
        # 2021: Ethereum 14.8% against BNB 7.7%, a 7.1 point gap.
        assets = batch(2021, "ethereum", 319, 1831) + batch(2021, "bnb", 314, 3755)
        section = self.section(assets)
        self.assertEqual(section["findings"], [])
        self.assertEqual(section["pairs_checked"], 1)

    def test_groups_are_only_compared_within_one_year(self):
        assets = batch(2020, "ethereum", 400, 200) + batch(2021, None, 10, 590)
        self.assertEqual(self.section(assets)["findings"], [])

    def test_the_snapshot_year_is_left_out(self):
        assets = batch(2026, "ethereum", 400, 200) + batch(2026, None, 10, 590)
        self.assertEqual(self.section(assets, 2026)["findings"], [])
        self.assertEqual(len(self.section(assets, 2027)["findings"]), 1)
        self.cfg["year_findings"]["exclude_current_year"] = False
        self.assertEqual(len(self.section(assets, 2026)["findings"]), 1)

    def test_small_groups_and_repeated_groups_are_skipped(self):
        assets = batch(2022, "ethereum", 400, 200) + batch(2022, None, 10, 400)  # no platform: 410 < 500
        self.assertEqual(self.section(assets)["findings"], [])
        three = batch(2022, "ethereum", 450, 150) + batch(2022, None, 10, 590) + batch(2022, "bnb", 300, 300)
        ids = [f["id"] for f in self.section(three)["findings"]]
        self.assertEqual(ids, ["2022-chain-ethereum-vs-native"])  # BNB against no platform would reuse a group

    def test_chain_findings_are_shown_before_tag_findings(self):
        self.cfg["findings"]["exclude_groups"] = []  # the no-tag group stands in for a second tag group
        tagged = [dict(a, tags=["memes"]) for a in batch(2021, "ethereum", 500, 100)]
        assets = (
            tagged + batch(2021, "ethereum", 10, 590) + batch(2022, "ethereum", 169, 1020) + batch(2022, None, 20, 485)
        )
        ids = [f["id"] for f in self.section(assets)["findings"]]
        self.assertEqual(ids[0], "2022-chain-ethereum-vs-native")
        self.assertTrue(ids[1].startswith("2021-tag-memes-vs-"), ids)

    def test_the_no_tag_group_is_never_one_side_of_a_finding(self):
        # ADR 0037: memes 500 of 600 against no listed tag 10 of 600 passes the rule, but assets with no listed tag
        # are mostly untracked, so the pair measures tracking. With the exclusion lifted the same data is a finding.
        tagged = [dict(a, tags=["memes"]) for a in batch(2021, "ethereum", 500, 100)]
        assets = tagged + batch(2021, "ethereum", 10, 590)
        self.assertEqual(self.section(assets)["findings"], [])
        self.cfg["findings"]["exclude_groups"] = []
        self.assertEqual([f["id"] for f in self.section(assets)["findings"]], ["2021-tag-memes-vs-no-tag"])

    def test_tag_coverage_by_status(self):
        # Counted by hand: 2021 memes 3 active + 1 untracked; no tag 1 active, 4 untracked, 2 inactive; 2022 memes
        # 1 inactive; one active asset with no date counts overall only.
        def asset(year, status, tags):
            return {"status": status, "birth": f"{year}-05-01" if year else None, "tags": tags, "platform": None}

        assets = (
            [asset(2021, "active", ["memes"])] * 3
            + [asset(2021, "untracked", ["memes"]), asset(2021, "active", [])]
            + [asset(2021, "untracked", [])] * 4
            + [asset(2021, "inactive", [])] * 2
            + [asset(2022, "inactive", ["memes", "other-tag"]), asset(None, "active", [])]
        )
        coverage = self.section(assets)["tag_coverage"]
        self.assertEqual(coverage["tags"], 1)
        self.assertEqual(
            coverage["statuses"],
            {"active": {"n": 5, "tagged": 3}, "inactive": {"n": 3, "tagged": 1}, "untracked": {"n": 5, "tagged": 1}},
        )
        years = {row["year"]: row["statuses"] for row in coverage["years"]}
        self.assertEqual(sorted(years), [2021, 2022])
        self.assertEqual(years[2021]["active"], {"n": 4, "tagged": 3})
        self.assertEqual(years[2021]["untracked"], {"n": 5, "tagged": 1})
        self.assertEqual(years[2022]["inactive"], {"n": 1, "tagged": 1})
        self.assertEqual(years[2022]["active"], {"n": 0, "tagged": 0})

    def test_an_inactive_asset_is_not_active(self):
        assets = batch(2022, "ethereum", 169, 1020, "inactive") + batch(2022, None, 20, 485, "inactive")
        self.assertEqual(len(self.section(assets)["findings"]), 1)


class SymbolsTest(unittest.TestCase):
    def assets(self) -> list:
        rows = [("BTC", "active"), ("btc ", "active"), ("BTC", "untracked"), ("ETH", "active"), ("DOGE", "inactive")]
        rows += [("DOGE", "untracked")]
        return [{"symbol": s, "status": st} for s, st in rows]

    def test_counts_compare_symbols_without_case(self):
        section = symbols.build(self.assets(), config.load())
        self.assertEqual(section["assets"], 6)
        self.assertEqual(section["unique"], 3)
        self.assertEqual(section["shared_symbols"], 2)
        self.assertEqual(section["assets_sharing"], 5)
        self.assertEqual(section["active_shared_symbols"], 1)
        self.assertEqual(section["active_sharing_active"], 2)
        self.assertEqual(section["active_sharing_any"], 2)
        self.assertEqual(section["top"][0], {"symbol": "BTC", "n": 3, "active": 2})
        self.assertEqual(section["spotlight"][1], {"symbol": "ETH", "n": 1, "active": 1})

    def test_asset_page_counts_the_other_assets_with_its_symbol(self):
        cfg = config.load()
        fields = ("id", "symbol", "name", "status", "birth", "birth_source", "last", "quarter", "tag", "chain")
        rows = [
            [i, s, f"n{i}", st, None, None, None, None, "no-tag", "native"]
            for i, (s, st) in enumerate([("BTC", "active"), ("btc", "active"), ("BTC", "untracked"), ("ETH", "active")])
        ]
        assets = Assets({"fields": list(fields), "rows": rows}, cfg)
        self.assertEqual(assets.symbol_peers(0), (2, 1))
        self.assertEqual(assets.symbol_peers(2), (2, 2))
        self.assertEqual(assets.symbol_peers(3), (0, 0))


if __name__ == "__main__":
    unittest.main()
