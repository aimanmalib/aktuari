"""The inactive share by group (ADR 0004, 0013): Wilson interval, counting rules and the model section."""

from __future__ import annotations

import unittest

from aktuari import cohorts, model, share
from aktuari.cohorts import Grouper
from tests.test_groups import config_with


def asset(i: int, status: str, added: str | None, tags=(), platform=None) -> dict:
    return {"id": i, "status": status, "added": added, "birth": None, "tags": list(tags), "platform": platform}


class WilsonTest(unittest.TestCase):
    def test_textbook_values(self):
        # 5 of 10 at 95 %: 0.2366..0.7634 (Wilson 1927; Newcombe 1998 table I gives 0.2366, 0.7634).
        p, lo, hi = share.wilson(5, 10, 0.95)
        self.assertEqual(p, 0.5)
        self.assertAlmostEqual(lo, 0.2366, places=4)
        self.assertAlmostEqual(hi, 0.7634, places=4)
        # 0 of 10: the lower bound is 0 and the upper is z^2 / (n + z^2).
        p, lo, hi = share.wilson(0, 10, 0.95)
        self.assertEqual((p, lo), (0.0, 0.0))
        self.assertAlmostEqual(hi, 1.959964**2 / (10 + 1.959964**2), places=6)

    def test_interval_holds_the_share_and_stays_in_bounds(self):
        for n in (1, 2, 7, 100, 10_000):
            for k in {0, 1, n // 2, n - 1, n}:
                if 0 <= k <= n:
                    p, lo, hi = share.wilson(k, n, 0.95)
                    self.assertTrue(0.0 <= lo <= p <= hi <= 1.0, (k, n, lo, p, hi))

    def test_wider_level_gives_a_wider_interval(self):
        _, lo95, hi95 = share.wilson(30, 100, 0.95)
        _, lo99, hi99 = share.wilson(30, 100, 0.99)
        self.assertLess(lo99, lo95)
        self.assertGreater(hi99, hi95)

    def test_bad_input_is_refused(self):
        for k, n, level in ((1, 0, 0.95), (3, 2, 0.95), (-1, 2, 0.95), (1, 2, 1.0)):
            with self.assertRaises(ValueError):
                share.wilson(k, n, level)


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config_with(share__min_n_per_group=3, groups__tags__top_n=1, groups__chains__top_n=1)
        eth = {"slug": "ethereum", "name": "Ethereum"}
        self.assets = [
            asset(1, "active", "2021-02-01", ["memes"], eth),
            asset(2, "inactive", "2021-03-01", ["memes"], eth),
            asset(3, "inactive", "2021-01-15", ["memes"]),
            asset(4, "active", "2022-05-01"),
            asset(5, "untracked", "2021-02-01", ["memes"]),
            asset(6, "inactive", None, ["memes"]),
        ]

    def build(self) -> dict:
        dated = share.dated(self.assets)
        return share.build(dated, self.cfg, Grouper.from_assets(dated, self.cfg, model.parse_moment))

    def test_counts_follow_the_rules(self):
        section = self.build()
        self.assertEqual(section["overall"]["n"], 4)
        self.assertEqual(section["overall"]["inactive"], 2)
        self.assertEqual(section["overall"]["share"], 0.5)
        self.assertEqual(section["excluded"], {"untracked": 1})
        self.assertEqual(section["no_birth"], {"inactive": 1})
        self.assertEqual(section["birth_field"], "date_added")

    def test_groups_by_added_quarter_tag_and_chain(self):
        groups = self.build()["groups"]
        quarters = {g["key"]: (g["n"], g["inactive"]) for g in groups["quarter"]}
        self.assertEqual(quarters, {"2021-q1": (3, 2), "2022-q2": (1, 0)})
        tags = {g["key"]: (g["n"], g["inactive"]) for g in groups["tag"]}
        self.assertEqual(tags, {"memes": (3, 2), "no-tag": (1, 0)})
        chains = {g["key"]: (g["n"], g["inactive"]) for g in groups["chain"]}
        self.assertEqual(chains, {"native": (2, 1), "ethereum": (2, 1)})

    def test_small_groups_keep_counts_but_no_share(self):
        quarters = {g["key"]: g for g in self.build()["groups"]["quarter"]}
        self.assertIsNotNone(quarters["2021-q1"]["share"])
        small = quarters["2022-q2"]
        self.assertEqual((small["n"], small["share"], small["lower"], small["upper"]), (1, None, None, None))

    def test_no_dated_asset_gives_no_share(self):
        self.assets = [asset(1, "untracked", "2021-01-01")]
        self.assertEqual(self.build()["overall"], {"n": 0, "inactive": 0, "share": None, "lower": None, "upper": None})

    def test_untracked_assets_do_not_pick_the_groups(self):
        # Untracked assets stay out of every share, so a tag or chain carried only by them must not take a group slot.
        self.assets += [
            asset(10 + i, "untracked", "2021-01-01", ["xstocks"], {"slug": "rh", "name": "RH"}) for i in range(9)
        ]
        dated = share.dated(self.assets)
        self.assertEqual(cohorts.rank_tags(dated, self.cfg, model.parse_moment), ["memes"])
        self.assertEqual(cohorts.rank_chains(dated, self.cfg), [{"slug": "ethereum", "name": "Ethereum"}])

    def test_check_names_missing_parts(self):
        section = self.build()
        self.assertEqual(share.check(section), [])
        del section["groups"]["tag"], section["overall"]
        self.assertEqual(len(share.check(section)), 2)


class CensusTest(unittest.TestCase):
    """The three-status census (ADR 0025): active share out of all listed assets, untracked counted on its own."""

    def setUp(self):
        self.cfg = config_with(census__min_n_per_year=3)
        self.assets = [
            asset(1, "active", "2021-02-01"),
            asset(2, "inactive", "2021-03-01"),
            asset(3, "untracked", "2021-01-15"),
            asset(4, "untracked", "2021-11-30T12:00:00.000Z"),
            asset(5, "active", "2022-05-01"),
            asset(6, "inactive", None),
        ]

    def test_overall_counts_every_status_and_the_active_share_of_all(self):
        section = share.census(self.assets, self.cfg)
        overall = section["overall"]
        self.assertEqual(overall["by_status"], {"active": 2, "inactive": 2, "untracked": 2})
        self.assertEqual((overall["n"], overall["active"]), (6, 2))
        p, lo, hi = share.wilson(2, 6, 0.95)
        expected = tuple(round(v, 6) for v in (p, lo, hi))
        self.assertEqual((overall["share"], overall["lower"], overall["upper"]), expected)
        self.assertEqual(section["no_year"], {"active": 0, "inactive": 1, "untracked": 0})
        self.assertEqual(share.check_census(section), [])

    def test_years_follow_the_date_added_and_small_years_keep_counts_only(self):
        years = {row["year"]: row for row in share.census(self.assets, self.cfg)["years"]}
        self.assertEqual(sorted(years), [2021, 2022])
        self.assertEqual(years[2021]["by_status"], {"active": 1, "inactive": 1, "untracked": 2})
        self.assertEqual((years[2021]["n"], years[2021]["active"], years[2021]["share"]), (4, 1, 0.25))
        self.assertEqual((years[2022]["n"], years[2022]["share"], years[2022]["lower"]), (1, None, None))

    def test_untracked_is_not_folded_into_inactive(self):
        # The inactive share keeps untracked out (K6); the census reports it as its own status, never as inactive.
        section = share.census(self.assets, self.cfg)
        self.assertEqual(section["overall"]["by_status"]["inactive"], 2)
        dated = share.dated(self.assets)
        shares = share.build(dated, self.cfg, Grouper.from_assets(dated, self.cfg, model.parse_moment))
        self.assertEqual(shares["excluded"], {"untracked": 2})

    def test_an_unknown_status_is_set_aside(self):
        self.assets.append(asset(9, "delisted", "2021-01-01"))
        section = share.census(self.assets, self.cfg)
        self.assertEqual(section["other_status"], {"delisted": 1})
        self.assertEqual(section["overall"]["n"], 6)

    def test_year_field_must_be_the_share_birth_field(self):
        self.cfg["census"]["year_field"] = "first_historical_data"
        with self.assertRaises(ValueError):
            share.census(self.assets, self.cfg)

    def test_groups_count_every_status_per_tag_and_chain(self):
        # ADR 0044: the active share per group counts untracked assets too, unlike the inactive share (ADR 0004).
        self.assets[2]["platform"] = {"slug": "ethereum"}
        self.assets[3]["platform"] = {"slug": "ethereum"}
        dated = share.dated(self.assets)
        grouper = Grouper.from_assets(dated, self.cfg, model.parse_moment)
        groups = share.census_groups(dated, self.cfg, grouper)
        self.assertEqual(sorted(groups), ["chain", "tag"])
        for rows in groups.values():
            self.assertEqual(sum(r["n"] for r in rows), 6)
            self.assertEqual(sum(r["active"] for r in rows), 2)
        chains = {r["key"]: r for r in groups["chain"]}
        untracked = [r for r in chains.values() if r["by_status"]["untracked"]]
        self.assertEqual(sum(r["by_status"]["untracked"] for r in untracked), 2)

    def test_check_names_a_census_that_does_not_add_up(self):
        section = share.census(self.assets, self.cfg)
        section["years"][0]["n"] -= 1
        self.assertEqual(len(share.check_census(section)), 1)

    def test_the_model_carries_the_census(self):
        assets = [{**a, "birth": a["added"], "last": "2026-01-01"} for a in self.assets]
        built = model.build(assets, [], self.cfg, snapshot_at="2026-12-04T19:00:40Z", source_kind="synthetic")
        self.assertEqual(built["census"]["overall"]["n"], 6)
        self.assertEqual(model.check(built), [])


if __name__ == "__main__":
    unittest.main()
