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


if __name__ == "__main__":
    unittest.main()
