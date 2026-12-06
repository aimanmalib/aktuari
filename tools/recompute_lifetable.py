"""Recompute the life table from the raw monthly rankings and compare it with `data/lifetable.json` (ADR 0031, H7).

`aktuari kira` writes the life table with `aktuari.lifetable`. This script checks it without that code: it reads the
receipts the table says it was made from (`source.receipts`) straight from the SQLite file, opens each raw gzip body,
checks its SHA-256, and counts again with its own code: each asset's first and last ranked month, who left the
ranking (missing from the last `exit_after_missing` snapshots), the Kaplan-Meier share still ranked per 1,000 at each
published horizon with its Greenwood log-log band, overall and per entry year, the counts, and how many assets of each
listing status were ever ranked. Only `aktuari.config` is shared with the pipeline (to read the same settings).

    python tools/recompute_lifetable.py [--config config/aktuari.json] [--table data/lifetable.json]
                                        [--catalogue data/catalogue.json] [--database ...] [--raw-dir ...]

Exit 0 when every number matches, 1 when any differs or a body does not match its receipt, 2 when inputs are missing.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aktuari import config  # noqa: E402


class InputError(RuntimeError):
    pass


def ranked(database: Path, raw_dir: Path, table: dict) -> tuple[dict[int, list[int]], int]:
    """({id: sorted snapshot indexes}, bodies checked) from exactly the bodies the table lists."""
    if not database.is_file():
        raise InputError(f"no rankings store at {database}")
    wanted = list(table["source"]["receipts"])
    index = {day: i for i, day in enumerate(table["dates"])}
    conn = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    rows = conn.execute(
        "SELECT sha256, params, raw_path FROM receipts WHERE endpoint = ? AND http_status = 200",
        (table["source"]["endpoint"],),
    ).fetchall()
    conn.close()
    by_sha: dict[str, tuple[str, str]] = {}
    for sha, params, raw_path in rows:
        if sha in by_sha and json.loads(by_sha[sha][0])["date"] != json.loads(params)["date"]:
            raise InputError(f"body {sha[:12]} is stored for two dates")
        by_sha.setdefault(sha, (params, raw_path))
    months: dict[int, set[int]] = defaultdict(set)
    for sha in wanted:
        if sha not in by_sha:
            raise InputError(f"receipt {sha[:12]} is not in the store")
        params, raw_path = by_sha[sha]
        body = gzip.decompress((raw_dir / raw_path).read_bytes())
        if hashlib.sha256(body).hexdigest() != sha:
            raise InputError(f"body {raw_path} does not match its receipt")
        month = index[json.loads(params)["date"][:7]]
        for row in json.loads(body)["data"]:
            months[row["id"]].add(month)
    return {k: sorted(v) for k, v in months.items()}, len(wanted)


def km(pairs: list[tuple[int, bool]], z: float):
    """A function t -> (S, lower, upper): product-limit with Greenwood variance and a log-log band."""
    steps, s, var, n = [], 1.0, 0.0, len(pairs)
    by_time: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for t, e in pairs:
        by_time[t][0 if e else 1] += 1
    for t in sorted(by_time):
        d, c = by_time[t]
        if d:
            s *= 1 - d / n
            var = var + d / (n * (n - d)) if n > d else math.inf
        steps.append((t, s, var))
        n -= d + c

    def at(t: int) -> tuple[float, float, float]:
        point = [x for x in steps if x[0] <= t]
        if not point:
            return 1.0, 1.0, 1.0
        _, sv, v = point[-1]
        if sv in (0.0, 1.0) or math.isinf(v):
            return sv, sv, sv
        half = z * math.sqrt(v) / abs(math.log(sv))
        centre = math.log(-math.log(sv))
        return sv, math.exp(-math.exp(centre + half)), math.exp(-math.exp(centre - half))

    return at


def run(cfg: dict, table: dict, catalogue: dict, database: Path, raw_dir: Path) -> dict:
    rules = cfg["life_table"]
    months, checked = ranked(database, raw_dir, table)
    last = len(table["dates"]) - 1
    z = NormalDist().inv_cdf(1 - (1 - cfg["definitions"]["confidence_level"]) / 2)
    per = rules["per"]
    groups: dict[str, list[tuple[int, bool]]] = defaultdict(list)
    first_snapshot = 0
    for ranks in months.values():
        first_snapshot += ranks[0] == 0
        if ranks[0] == 0 and rules["exclude_first_snapshot"]:
            continue
        gone = ranks[-1] <= last - rules["exit_after_missing"]
        pair = ((ranks[-1] if gone else last) - ranks[0] + 1, gone)
        groups["all"].append(pair)
        groups[table["dates"][ranks[0]][:4]].append(pair)
    fields = catalogue["fields"]
    listed: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for row in catalogue["rows"]:
        listed[row[fields.index("status")]][0 if row[fields.index("id")] in months else 1] += 1
    mine = {
        "counts.assets_ranked": len(months),
        "counts.first_snapshot": first_snapshot,
        "counts.on_curve": len(groups["all"]),
        "counts.exited": sum(e for _, e in groups["all"]),
    }
    for status, (ever, never) in listed.items():
        mine[f"status.{status}.ever"], mine[f"status.{status}.never"] = ever, never
    published = {k: _dig(table, k) for k in mine}
    cohorts = [("all", table["all"])] + [(y["year"], y) for y in table["years"] if "horizons" in y]
    for name, cohort in cohorts:
        at = km(groups[name], z)
        for row in cohort["horizons"]:
            s, lo, hi = at(row["months"])
            for key, value in (("per", s), ("lo", lo), ("hi", hi)):
                mine[f"{name}.{row['months']}.{key}"] = round(value * per)
                published[f"{name}.{row['months']}.{key}"] = row[key]
    differences = [f"{k}: published {published[k]}, recomputed {v}" for k, v in mine.items() if published[k] != v]
    return {"bodies_checked": checked, "numbers_checked": len(mine), "differences": differences}


def _dig(document: dict, dotted: str):
    node = document
    for part in dotted.split("."):
        node = node.get(part) if isinstance(node, dict) else None
    return node


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("config", "table", "catalogue", "database", "raw-dir"):
        parser.add_argument(f"--{name}", default=None)
    args = parser.parse_args(argv)
    try:
        cfg = config.load(args.config)
        paths = cfg["paths"]
        table_path = Path(args.table or ROOT / paths["life_table"])
        catalogue_path = Path(args.catalogue or ROOT / paths["catalogue"])
        if not table_path.is_file() or not catalogue_path.is_file():
            raise InputError(f"need {table_path} and {catalogue_path}")
        summary = run(
            cfg,
            json.loads(table_path.read_text("utf-8")),
            json.loads(catalogue_path.read_text("utf-8")),
            Path(args.database or ROOT / paths["rankings_database"]),
            Path(args.raw_dir or ROOT / paths["rankings_raw_dir"]),
        )
    except (InputError, config.ConfigError, OSError, KeyError) as exc:
        print(f"recompute_lifetable: FAIL: {exc}", file=sys.stderr)
        return 2
    for line in summary["differences"]:
        print(f"recompute_lifetable: DIFF {line}")
    print(
        f"recompute_lifetable: {summary['bodies_checked']} bodies match their receipts; "
        f"{summary['numbers_checked']} numbers compared; {len(summary['differences'])} differences"
    )
    return 1 if summary["differences"] else 0


if __name__ == "__main__":
    sys.exit(main())
