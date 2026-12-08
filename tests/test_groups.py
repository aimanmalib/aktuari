"""Groups, the findings rule, the fate table and the CSV downloads (PRD S3, K7, K8, K9, K18)."""

from __future__ import annotations

import copy
import csv
import io
import math
import re
import tempfile
import unittest
from pathlib import Path

from aktuari import cohorts, config, fate, findings, groups, model
from aktuari.site import bars, build, downloads, pages, sharechart
from aktuari.site.fmt import markdown
from tests.test_site import small

SNAPSHOT = "2026-01-01T00:00:00Z"


def asset(i: int, birth: str | None, status: str = "active", last: str | None = None, tags=(), platform=None) -> dict:
    return {"id": i, "status": status, "birth": birth, "last": last, "tags": list(tags), "platform": platform}


def config_with(**changes) -> dict:
    cfg = copy.deepcopy(config.load())
    # Ranking tests must not depend on the real groups frozen in config (tools/freeze_groups.py).
    for name in ("tags", "chains"):
        cfg["groups"][name].update(frozen=False, list=[])
    for dotted, value in changes.items():
        node = cfg
        *parents, leaf = dotted.split("__")
        for part in parents:
            node = node[part]
        node[leaf] = value
    return cfg


class GrouperTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config_with(groups__tags__top_n=2, groups__chains__top_n=1)

    def test_quarter_tag_and_chain_keys(self):
        eth = {"slug": "ethereum", "name": "Ethereum"}
        sol = {"slug": "solana", "name": "Solana"}
        assets = [
            asset(1, "2021-02-03", tags=["memes", "a-portfolio"], platform=eth),
            asset(2, "2021-05-01", tags=["memes"], platform=eth),
            asset(3, "2020-11-30", tags=["defi"], platform=sol),
            asset(4, "2019-01-01", tags=["gaming", "gaming-2"]),
            asset(5, "2021-08-01", tags=["a-portfolio", "b-portfolio"]),
        ]
        grouper = cohorts.Grouper.from_assets(assets, self.cfg, model.parse_moment)
        # Portfolio tags never rank; 'gaming' only appears on an asset born before the cutoff year, so it is not ranked.
        self.assertEqual(grouper.tags, ["memes", "defi"])
        self.assertEqual(
            [grouper.keys(a) for a in assets[:3]],
            [
                {"quarter": "2021-q1", "tag": "memes", "chain": "ethereum"},
                {"quarter": "2021-q2", "tag": "memes", "chain": "ethereum"},
                {"quarter": "2020-q4", "tag": "defi", "chain": "other"},
            ],
        )
        self.assertEqual(grouper.keys(assets[3])["chain"], "native")
        self.assertEqual(grouper.keys(assets[4])["tag"], "no-tag")
        self.assertEqual(grouper.order("tag", ["no-tag", "defi", "memes"]), ["memes", "defi", "no-tag"])
        self.assertEqual(grouper.order("chain", ["other", "ethereum", "native"]), ["native", "ethereum", "other"])
        self.assertIsNone(grouper.label("chain", "native"))
        self.assertEqual(grouper.label("chain", "ethereum"), "Ethereum")
        self.assertEqual(grouper.label("quarter", "2021-q1"), "2021 Q1")

    def test_frozen_lists_win_over_ranking(self):
        cfg = config_with(groups__tags__list=["defi"], groups__tags__frozen=True)
        self.assertEqual(cohorts.rank_tags([asset(1, "2022-01-01", tags=["memes"])], cfg, model.parse_moment), ["defi"])

    def test_safe_key(self):
        self.assertEqual(cohorts.safe_key("Ethereum (ERC-20)"), "ethereum-erc-20")
        self.assertEqual(cohorts.safe_key("***"), "unnamed")


class MinimumSizeTest(unittest.TestCase):
    def test_a_group_below_the_minimum_gets_no_curve(self):
        cfg = config_with(definitions__min_n_per_curve=3)
        data = {"a": ([1.0, 2.0, 3.0], [True, False, True]), "b": ([1.0, 4.0], [True, True])}
        grouper = cohorts.Grouper(cfg, ["a", "b"], [], model.parse_moment)
        summary, drawn = groups.dimension("tag", data, cfg, grouper, model.summarise)
        by_key = {g["key"]: g for g in summary["groups"]}
        self.assertIsNotNone(by_key["a"]["curve"])
        self.assertIsNone(by_key["b"]["curve"])
        self.assertEqual((by_key["b"]["n"], by_key["b"]["events"]), (2, 2))
        self.assertEqual(list(drawn), ["a"])
        self.assertIsNone(summary["test"], "a log-rank test needs two drawn groups")

    def test_groups_without_events_skip_the_test_and_say_why(self):
        cfg = config_with(definitions__min_n_per_curve=2)
        data = {"a": ([1.0, 2.0, 3.0], [False] * 3), "b": ([1.0, 4.0], [False] * 2)}
        grouper = cohorts.Grouper(cfg, ["a", "b"], [], model.parse_moment)
        skipped = []
        summary, _ = groups.dimension("tag", data, cfg, grouper, model.summarise, skipped)
        self.assertIsNone(summary["test"])
        self.assertTrue(all(g["vs_rest"] is None for g in summary["groups"]))
        self.assertEqual({s["test"] for s in skipped}, {"tag:a-vs-rest", "tag:b-vs-rest", "tag:all"})
        self.assertEqual({s["reason"] for s in skipped}, {"no events in any group"})


class FindingsRuleTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.load()
        self.rule = config.get(self.cfg, "findings")

    def side(self, n: int, s: float, half: float = 0.02, key: str = "a") -> dict:
        return {
            "key": key,
            "label": key,
            "n": n,
            "inactive": round(n * s),
            "share": s,
            "lower": s - half,
            "upper": s + half,
        }

    def test_each_condition_can_reject(self):
        n, gap = self.rule["min_n_per_group"], self.rule["min_diff_points"] / 100
        self.assertTrue(findings.qualifies(self.side(n, 0.5), self.side(n, 0.5 + gap + 0.01), self.cfg))
        self.assertFalse(findings.qualifies(self.side(n - 1, 0.5), self.side(n, 0.5 + gap + 0.01), self.cfg))
        self.assertFalse(findings.qualifies(self.side(n, 0.5), self.side(n, 0.5 + gap - 0.01), self.cfg))
        wide = gap  # intervals this wide overlap even across the gap
        self.assertFalse(findings.qualifies(self.side(n, 0.5, wide), self.side(n, 0.5 + gap + 0.01, wide), self.cfg))
        no_share = {**self.side(n, 0.9), "share": None, "lower": None, "upper": None}
        self.assertFalse(findings.qualifies(no_share, self.side(n, 0.1), self.cfg))

    def test_two_proportion_test_matches_the_closed_form(self):
        # 30/100 against 10/100: pooled 0.2, z = 0.2 / sqrt(0.2 * 0.8 * 0.02) = 3.5355..., z^2 = 12.5.
        test = findings.two_proportion({"n": 100, "inactive": 30}, {"n": 100, "inactive": 10})
        self.assertAlmostEqual(test["statistic"], 12.5, places=6)
        self.assertEqual(test["df"], 1)
        self.assertAlmostEqual(test["p"], math.erfc(math.sqrt(12.5) / math.sqrt(2)), places=7)
        with self.assertRaises(findings.TestUndefined):
            findings.two_proportion({"n": 10, "inactive": 0}, {"n": 20, "inactive": 0})

    def test_an_excluded_group_is_never_one_side_of_a_finding(self):
        # ADR 0037: the no-tag group (67.8% inactive, mostly untracked assets) against a tag group passes the rule;
        # `findings.exclude_groups` keeps it out of the findings, and the pair returns when the rule is lifted.
        n = self.rule["min_n_per_group"]
        rows = {"tag": [self.side(n, 0.68, key="no-tag"), self.side(n, 0.01, key="solana-ecosystem")]}
        self.assertIn("tag:no-tag", self.rule["exclude_groups"])
        self.assertEqual(findings.select(rows, self.cfg), [])
        cfg = copy.deepcopy(self.cfg)
        cfg["findings"]["exclude_groups"] = []
        self.assertEqual([f["id"] for f in findings.select(rows, cfg)], ["tag-no-tag-vs-solana-ecosystem"])

    def test_a_pair_without_a_test_is_not_a_finding(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["findings"].update(min_diff_points=0, require_non_overlapping_ci=False)
        n = self.rule["min_n_per_group"]
        rows = [self.side(n, 0.0, 0.0, "a"), self.side(n, 0.0, 0.0, "b")]
        skipped = []
        self.assertEqual(findings.select({"tag": rows}, cfg, skipped), [])
        self.assertEqual(
            skipped, [{"test": "finding:tag-a-vs-b", "reason": "both groups have the same share of 0 or 1"}]
        )

    def test_no_group_is_used_more_than_the_limit(self):
        # One group far above three others: every pair with it qualifies, but the list must not repeat it.
        n = self.rule["min_n_per_group"]
        rows = [self.side(n, 0.7, key="high")] + [self.side(n, 0.01 * i, 0.005, f"low{i}") for i in (1, 2, 3)]
        found = findings.select({"chain": rows}, self.cfg)
        self.assertEqual([f["id"] for f in found], ["chain-high-vs-low1"])
        cfg = copy.deepcopy(self.cfg)
        cfg["findings"]["max_per_group"] = 2
        found = findings.select({"chain": rows}, cfg)
        self.assertEqual([f["id"] for f in found], ["chain-high-vs-low1", "chain-high-vs-low2"])
        a, b = found[0]["groups"]
        self.assertEqual((a["key"], b["key"], found[0]["diff_points"]), ("high", "low1", 69.0))

    def test_the_gap_is_counted_from_the_counts_not_the_rounded_shares(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["findings"].update(min_n_per_group=1, min_diff_points=0, require_non_overlapping_ci=False)

        def row(key: str, inactive: int, n: int) -> dict:
            share = round(inactive / n, 6)  # the model's rounding
            return {"key": key, "label": key, "n": n, "inactive": inactive, "share": share, "lower": 0, "upper": 1}

        found = findings.select({"chain": [row("a", 167, 1189), row("b", 20, 505)]}, cfg)
        self.assertEqual(found[0]["diff_points"], 10.09)  # 10.08 from the rounded shares

    def test_fixture_findings_follow_the_rule(self):
        doc = build.load_model(config.ROOT / config.get(self.cfg, "paths.fixture_model"))
        self.assertTrue(doc["findings"], "the fixture should exercise at least one finding")
        self.assertLessEqual(len(doc["findings"]), self.rule["max_count"])
        gaps = [f["diff_points"] for f in doc["findings"]]
        self.assertEqual(gaps, sorted(gaps, reverse=True))
        rows = {(d, r["key"]): r for d, group in doc["share"]["groups"].items() for r in group}
        for found in doc["findings"]:
            a, b = found["groups"]
            self.assertGreaterEqual(a["share"], b["share"])
            self.assertTrue(findings.qualifies(a, b, self.cfg))
            for side in (a, b):
                self.assertEqual(side, {k: rows[(found["dimension"], side["key"])][k] for k in side})


class FateTest(unittest.TestCase):
    def test_row_counts_today_status_and_rank(self):
        current = {
            1: {"status": "active", "rank": 3},
            2: {"status": "active", "rank": 250},
            3: {"status": "inactive", "rank": None},
            4: {"status": "untracked", "rank": None},
        }
        row = fate.row({"date": "2018-01-01", "ids": [1, 2, 3, 4, 5]}, current, top=100)
        self.assertEqual(
            row,
            {"date": "2018-01-01", "n": 5, "active": 2, "inactive": 1, "untracked": 1, "unknown": 1, "still_top": 1},
        )

    def test_no_history_means_no_table(self):
        self.assertIsNone(fate.table([], {}, config.load()))


class DownloadsAndPagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = config.load()
        cls.model = build.load_model(config.ROOT / config.get(cls.cfg, "paths.fixture_model"))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "site"
        build.build(cls.cfg, cls.model, cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def read(self, path: str) -> str:
        return (self.out / path / "index.html").read_text(encoding="utf-8")

    def test_csv_holds_derived_statistics_only(self):
        for name, text in downloads.files(self.model).items():
            header = next(csv.reader(io.StringIO(text)))
            for column in header:
                self.assertNotIn(column, ("id", "name", "symbol", "slug", "birth", "last"), f"{name}: {column}")
            self.assertEqual((self.out / "data" / name).read_text(encoding="utf-8"), text)
        rows = list(csv.DictReader(io.StringIO(downloads.shares(self.model))))
        min_n = self.model["share"]["min_n"]
        self.assertTrue(
            all(r["share_inactive"] == "" for r in rows if int(r["n"]) < min_n), "a share below the minimum"
        )

    def test_a_share_is_given_only_at_or_above_the_minimum(self):
        min_n = self.model["share"]["min_n"]
        seen = {True: 0, False: 0}
        for dimension, rows in self.model["share"]["groups"].items():
            for entry in rows:
                text = self.read(f"kohort/{dimension}-{entry['key']}")
                mark = re.search(r'<g class="share-mark is-here">.*?</g>', text, re.S).group(0)
                given = 'class="share-dot"' in mark
                self.assertEqual(given, entry["n"] >= min_n, f"{dimension}-{entry['key']} n={entry['n']}")
                seen[given] += 1
        self.assertTrue(seen[True] and seen[False], "the fixture should exercise groups with and without a share")

    def test_finding_pages_state_n_interval_and_test(self):
        for found in self.model["findings"]:
            text = self.read(f"dapatan/{found['id']}")
            for side in found["groups"]:
                self.assertIn(f"{side['n']:,}", text)
                self.assertIn(f"{side['lower'] * 100:.1f}–{side['upper'] * 100:.1f}%", text)
            self.assertIn("χ²", text)
            here = re.findall(r'<g class="share-mark is-here">', text)
            self.assertEqual(len(here), 2 * len(sharechart.FONT), "both groups singled out in each chart shape")
        home = self.read("")
        limit = config.get(self.cfg, "site.home_findings")
        fate_card = int(bool(self.model["fate_finding"]))  # the fate finding is listed after the year findings
        expected = min(limit, len(self.model["year_findings"]["findings"])) + fate_card
        self.assertEqual(len(re.findall(r'<li class="card"', home)), expected)

    def test_fate_page_and_empty_states(self):
        text = self.read("nasib")
        self.assertEqual(text.count('class="bars bars-'), 2)
        empty = small(self.model)
        empty["fate"] = None
        with tempfile.TemporaryDirectory() as tmp:
            build.build(self.cfg, empty, Path(tmp) / "s")
            fate_page = (Path(tmp) / "s" / "nasib" / "index.html").read_text(encoding="utf-8")
            self.assertFalse((Path(tmp) / "s" / "data" / "fate.csv").exists())
            self.assertFalse((Path(tmp) / "s" / "dapatan" / self.model["findings"][0]["id"]).exists())
        self.assertNotIn("<svg", fate_page.split('<main id="main"')[1])

    def test_sample_fate_has_no_plan_window_note(self):
        # The synthetic history spans every configured year; the window note is for a plan-limited real history.
        self.assertIsNone(self.model["fate"]["window_months"])
        self.assertNotIn("months only", self.read("nasib"))

    def test_table_notes_sit_outside_the_scrolling_box(self):
        # A caption inside an overflow box is cut off on a phone once the table is wider than the screen.
        for page in ("nasib", "kohort", "ms/nasib", "ms/kohort"):
            text = self.read(page)
            boxes = re.findall(r'<div class="scroll".*?</div>', text, re.S)
            self.assertTrue(boxes, page)
            for box in boxes:
                self.assertNotIn("<caption", box, page)
            self.assertIn('<p class="caption"', text, page)

    def test_bar_chart_margins_hold_the_tick_labels(self):
        # The last tick label ("100%") is centred on the right edge of the plot; half of it must fit in the margin.
        for kind, shape in bars.SHAPES.items():
            half = len(f"{bars.TICKS[-1]}%") * 0.7 * shape["font"] / 2
            self.assertGreaterEqual(shape["right"], half, kind)

    def test_feedback_page_reads_the_feedback_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            strings = build.i18n.load("ms")
            ctx = pages.Context(build.Text("ms", strings), self.cfg, self.model, root, (), "feedback")
            self.assertIn(strings["feedback.pending"][:20], pages.PAGES["feedback"](ctx))
            (root / "FEEDBACK.md").write_text("# Title\n\n## Point\n\n```sh\ncurl -s x\n```\n", encoding="utf-8")
            body = pages.PAGES["feedback"](ctx)
        self.assertIn('lang="en"', body)
        self.assertIn("<pre><code>curl -s x</code></pre>", body)
        self.assertNotIn("Title", body)

    def test_markdown_keeps_fenced_code_verbatim(self):
        self.assertEqual(markdown("```\n<a> & b\n\nc\n```"), "<pre><code>&lt;a&gt; &amp; b\n\nc</code></pre>")


if __name__ == "__main__":
    unittest.main()
