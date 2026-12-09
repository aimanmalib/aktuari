"""Recount "where they were 12 months later" from the raw monthly rankings and compare it with the site's (ADR 0051).

The site splits every rank-band cell (ADR 0038) into four outcomes at the end of the window with
`aktuari.rank_outcomes`, from the `ranks` part of `data/lifetable.json`. This script checks it without that code or
`aktuari.rank_hazard`: it reads the receipts the life table says it was made from (`source.receipts`) straight from
the SQLite file, opens each raw gzip body, checks its SHA-256, takes every asset's `cmc_rank` per month, and counts
again with its own code: per (rank band, age band) and per rank band, how many observations ended out of the ranking,
in a lower, the same or a higher rank band. Only `aktuari.config` (the settings) and the published counts are read
from the pipeline.

    python tools/recompute_outcomes.py [--config config/aktuari.json] [--table data/lifetable.json]
                                       [--database ...] [--raw-dir ...]

Exit 0 when every count matches, 1 when any differs or a body does not match its receipt, 2 when inputs are missing.
"""

from __future__ import annotations

import argparse
import bisect
import gzip
import hashlib
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aktuari import config, rank_outcomes  # noqa: E402


class InputError(RuntimeError):
    pass


def ranks_by_month(database: Path, raw_dir: Path, table: dict) -> tuple[dict[int, dict[int, int]], int]:
    """({id: {snapshot index: cmc_rank}}, bodies checked) from exactly the bodies the table lists."""
    if not database.is_file():
        raise InputError(f"no rankings store at {database}")
    index = {day: i for i, day in enumerate(table["dates"])}
    conn = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    rows = conn.execute(
        "SELECT sha256, params, raw_path FROM receipts WHERE endpoint = ? AND http_status = 200",
        (table["source"]["endpoint"],),
    ).fetchall()
    conn.close()
    by_sha = {sha: (params, raw_path) for sha, params, raw_path in rows}
    out: dict[int, dict[int, int]] = defaultdict(dict)
    for sha in table["source"]["receipts"]:
        if sha not in by_sha:
            raise InputError(f"receipt {sha[:12]} is not in the store")
        params, raw_path = by_sha[sha]
        body = gzip.decompress((raw_dir / raw_path).read_bytes())
        if hashlib.sha256(body).hexdigest() != sha:
            raise InputError(f"body {raw_path} does not match its receipt")
        month = index[json.loads(params)["date"][:7]]
        for row in json.loads(body)["data"]:
            if isinstance(row.get("cmc_rank"), int) and row["cmc_rank"] > 0:
                out[row["id"]][month] = row["cmc_rank"]
    return out, len(table["source"]["receipts"])


def recount(cfg: dict, months: dict[int, dict[int, int]], last: int) -> tuple[dict, dict]:
    """({(rank band, age band): [gone, lower, same, higher]}, {rank band: [...]}) counted from {id: {month: rank}}."""
    window = cfg["rank_hazard"]["window_months"]
    missing = cfg["life_table"]["exit_after_missing"]
    rank_bounds = cfg["rank_hazard"]["rank_bands"]
    age_bounds = cfg["rank_hazard"]["age_bands_months"]

    def band(value: int, bounds: list[int]) -> int:
        return bisect.bisect_right(bounds, value) - 1

    cells: dict[tuple[int, int], list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    pooled: dict[int, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for by_month in months.values():
        first = min(by_month)
        if first == 0 and cfg["life_table"]["exclude_first_snapshot"]:
            continue
        for t in range(first, last - window + 1):
            if t not in by_month:
                continue
            before = band(by_month[t], rank_bounds)
            ends = [by_month[m] for m in range(t + window - missing + 1, t + window + 1) if m in by_month]
            if not ends:
                kind = 0
            else:
                after = band(ends[-1], rank_bounds)
                kind = 1 if after > before else (2 if after == before else 3)
            cells[(before, band(t - first, age_bounds))][kind] += 1
            pooled[before][kind] += 1
    return dict(cells), dict(pooled)


def run(cfg: dict, table: dict, database: Path, raw_dir: Path) -> dict:
    months, checked = ranks_by_month(database, raw_dir, table)
    cells, pooled = recount(cfg, months, len(table["dates"]) - 1)
    published = rank_outcomes.compute(table, cfg) or {"cells": [], "by_band": []}
    shown = {f"cell {r[0]},{r[1]}": r[4] for r in published["cells"]}
    shown.update({f"band {r[0]}": r[3] for r in published["by_band"]})
    mine = {f"cell {b},{a}": v for (b, a), v in cells.items()}
    mine.update({f"band {b}": v for b, v in pooled.items()})
    differences = [
        f"{k}: published {shown.get(k)}, recounted {mine.get(k)}"
        for k in sorted(set(shown) | set(mine))
        if shown.get(k) != mine.get(k)
    ]
    return {"bodies_checked": checked, "numbers_checked": 4 * len(set(shown) | set(mine)), "differences": differences}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("config", "table", "database", "raw-dir"):
        parser.add_argument(f"--{name}", default=None)
    args = parser.parse_args(argv)
    try:
        cfg = config.load(args.config)
        paths = cfg["paths"]
        table_path = Path(args.table or ROOT / paths["life_table"])
        if not table_path.is_file():
            raise InputError(f"need {table_path}")
        summary = run(
            cfg,
            json.loads(table_path.read_text("utf-8")),
            Path(args.database or ROOT / paths["rankings_database"]),
            Path(args.raw_dir or ROOT / paths["rankings_raw_dir"]),
        )
    except (InputError, config.ConfigError, OSError, KeyError) as exc:
        print(f"recompute_outcomes: FAIL: {exc}", file=sys.stderr)
        return 2
    for line in summary["differences"]:
        print(f"recompute_outcomes: DIFF {line}")
    print(
        f"recompute_outcomes: {summary['bodies_checked']} bodies match their receipts; "
        f"{summary['numbers_checked']} counts compared; {len(summary['differences'])} differences"
    )
    return 1 if summary["differences"] else 0


if __name__ == "__main__":
    sys.exit(main())
