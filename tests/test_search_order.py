"""Search result order and the rank fields of the search index.

The order is the `order` function in site.js (between the `search-order:begin` and `search-order:end` markers); these
tests run that exact code under Node on a frozen fixture modelled on the catalogue of 8 December 2026 (ids are
CoinMarketCap ids; ranks are the 2026-12 monthly ranks). Many tokens share the symbol PEPE; the ranked Pepe must come
first, not the oldest one.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from aktuari.site import search_index

SITE_JS = Path(__file__).resolve().parents[1] / "aktuari" / "site" / "static" / "site.js"

# [id, symbol, name, status, added, chain, rank now, ranked month]
ROWS = [
    [22454, "PEPE", "PepePAD", "active", "2022-10-31", "eth", 4157, "2026-12"],
    [23450, "PEPE", "PepeSol", "active", "2023-02-08", "sol", 5370, "2026-12"],
    [24478, "PEPE", "Pepe", "active", "2023-04-17", "eth", 43, "2026-12"],
    [24549, "PEPE", "Arbi Pepe", "active", "2023-04-19", "arb", 4165, "2026-12"],
    [29084, "PEPE", "pepecoin on SOL", "untracked", "2024-01-19", "sol", 7343, "2026-12"],
    [21000, "PEPE", "Old Pepe", "inactive", "2021-01-01", "eth", 0, ""],
    [30000, "PEPE2", "Pepe 2", "active", "2024-01-01", "eth", 900, "2026-12"],
    [5426, "SOL", "Solana", "active", "2020-04-10", "sol", 7, "2026-12"],
    [16116, "SOL", "Wrapped Solana", "active", "2021-12-16", "sol", 303, "2026-12"],
    [11000, "SOL", "Sola", "inactive", "2019-01-01", "eth", 0, ""],
    [27872, "TRUMP", "MAGA (magamemecoin.com)", "active", "2023-08-18", "eth", 2217, "2026-12"],
    [29382, "TRUMP", "TRUMP", "active", "2024-02-13", "sol", 7376, "2026-12"],
    [35336, "TRUMP", "OFFICIAL TRUMP", "active", "2025-01-18", "sol", 105, "2026-12"],
    [20314, "LUNA", "Terra", "active", "2022-05-26", "cosmos", 638, "2026-12"],
    [33543, "LUNA", "Luna by Virtuals", "active", "2024-10-21", "base", 1600, "2026-12"],
    [4172, "LUNA", "Terra Classic", "inactive", "2019-07-26", "cosmos", 0, ""],
]


def order_source() -> str:
    text = SITE_JS.read_text(encoding="utf-8")
    start, end = text.index("search-order:begin"), text.index("search-order:end")
    return text[text.index("\n", start) + 1 : text.rindex("\n", 0, end)]


def run_order(source: str, query: str) -> list[int]:
    """Ids of the rows that match `query` (symbol or name prefix, as site.js filters), in the order `source` sorts."""
    script = (
        source
        + f"\nvar q = {json.dumps(query)}, rows = {json.dumps(ROWS)};\n"
        + "var found = rows.filter(function (r) {"
        " return r[1].toLowerCase().indexOf(q) === 0 || r[2].toLowerCase().indexOf(q) === 0; });\n"
        "found.sort(function (a, b) { return order(a, b, q); });\n"
        "process.stdout.write(JSON.stringify(found.map(function (r) { return r[0]; })));\n"
    )
    done = subprocess.run(["node", "-"], input=script, capture_output=True, text=True, timeout=60, check=True)
    return json.loads(done.stdout)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class SearchOrderTest(unittest.TestCase):
    def test_first_results(self):
        source = order_source()
        for query, first in (("pepe", 24478), ("sol", 5426), ("trump", 35336), ("luna", 20314)):
            with self.subTest(query=query):
                self.assertEqual(run_order(source, query)[0], first)

    def test_unranked_and_inactive_come_after_ranked_active(self):
        found = run_order(order_source(), "pepe")
        # exact symbol matches: active by rank, then untracked, then inactive and unranked; PEPE2 is only a prefix
        self.assertEqual(found, [24478, 22454, 24549, 23450, 29084, 21000, 30000])

    def test_date_order_is_red(self):
        """Sabotage: the old order (exact, then prefix, then date added) puts the oldest PEPE first."""
        old = (
            "function order(a, b, q) {\n"
            "  function rank(row) { var s = row[1].toLowerCase();"
            " if (s === q || row[2].toLowerCase() === q) return 0; return s.indexOf(q) === 0 ? 1 : 2; }\n"
            '  return rank(a) - rank(b) || (a[4] || "9").localeCompare(b[4] || "9") || a[0] - b[0];\n'
            "}\n"
        )
        self.assertNotEqual(run_order(old, "pepe")[0], 24478)


class _Ranks:
    def __init__(self, facts):
        self._facts = facts

    def facts(self, asset_id):
        return self._facts.get(asset_id)


class RankFieldsTest(unittest.TestCase):
    def test_rank_now_only_when_ranked_in_the_latest_month(self):
        life = type("Life", (), {})()
        life.ranks = _Ranks(
            {
                1: {"last_rank": 43, "last_month": "2026-12", "ranked_now": True},
                2: {"last_rank": 900, "last_month": "2024-03", "ranked_now": False},
            }
        )
        life.spell = lambda asset_id: {"state": "now", "before": False, "months": 30}
        self.assertEqual(search_index._rank_now(life, 1, None), [43, "2026-12", ""])
        self.assertEqual(search_index._rank_now(life, 2, None), [0, "", ""])
        self.assertEqual(search_index._rank_now(life, 3, None), [0, "", ""])

    def test_rate_is_the_cell_of_the_rank_and_age_today(self):
        # ADR 0041: the search result prints the card's rate. 30 rankings = 29 months since the first -> 12+ band.
        life = type("Life", (), {})()
        life.ranks = _Ranks({1: {"last_rank": 43, "last_month": "2026-12", "ranked_now": True}})
        table = {
            "rank_bands": [1, 101],
            "age_bands_months": [0, 12],
            "cells": [[0, 1, 900, 9, 40, 0.0102, 0.004, 0.03]],
        }
        life.spell = lambda asset_id: {"state": "now", "before": False, "months": 30}
        self.assertEqual(search_index._rank_now(life, 1, table), [43, "2026-12", "1.0"])
        # ranked in the first ranking: at least 29 months, same cell (ADR 0049)
        life.spell = lambda asset_id: {"state": "now", "before": True, "months": 30}
        self.assertEqual(search_index._rank_now(life, 1, table), [43, "2026-12", "1.0"])
        life.spell = lambda asset_id: {"state": "now", "before": False, "months": 5}  # cell without a number
        self.assertEqual(search_index._rank_now(life, 1, table), [43, "2026-12", ""])

    def test_site_js_shows_no_bare_id_as_a_rank(self):
        self.assertNotIn('"#" + row[0]', SITE_JS.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
