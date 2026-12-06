"""Recompute the published numbers from the raw CoinMarketCap responses and compare them with the model (PRD H7).

`aktuari kira` turns the stored responses into `data/model.json`. This script checks that step without using it: it
reads the receipts the model says it was computed from (`source.data_receipts`) straight from the SQLite file, opens
each raw gzip body, checks its SHA-256 against the receipt, and counts again with its own code: statuses, the share
inactive on CoinMarketCap overall and per group (quarter of `share.birth_field`, primary tag, chain, using the frozen
lists in config), the Wilson intervals, each published finding's rule and test, and the fate finding's row (the
historical top list against today's statuses and ranks), and the three-status census (counts by listing status and
the share active out of all listed assets, overall and per year added; ADR 0025). Only `aktuari.config` is shared
with the pipeline (to read the same settings).

    python tools/recompute.py [--config config/aktuari.json] [--model data/model.json]
                              [--database data/aktuari.sqlite] [--raw-dir data/mentah] [--json out.json]

Exit 0 when every number matches, 1 when any differs or a body does not match its receipt, 2 when inputs are missing.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aktuari import config  # noqa: E402

TOLERANCE = 1e-6  # the model rounds shares, bounds and statistics to 6 decimals
DIMENSIONS = ("quarter", "tag", "chain")


class InputError(RuntimeError):
    pass


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "unnamed"


def read_bodies(database: Path, raw_dir: Path, wanted: set[str]) -> tuple[list[dict], list[str]]:
    """(receipts with their decoded body, problems). Opened read-only: a wrong path is an error, never a new file."""
    if not database.is_file():
        raise InputError(f"no database at {database}")
    conn = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT endpoint, params, fetched_at, sha256, raw_path FROM receipts WHERE http_status = 200 ORDER BY id"
        ).fetchall()
    finally:
        conn.close()
    found, problems, seen = [], [], set()
    for endpoint, params, fetched_at, sha, raw_path in rows:
        if sha not in wanted or sha in seen:
            continue
        seen.add(sha)
        body = gzip.decompress((raw_dir / raw_path).read_bytes())
        if hashlib.sha256(body).hexdigest() != sha:
            problems.append(f"body {raw_path} does not match its receipt sha256 {sha[:12]}")
            continue
        found.append(
            {"endpoint": endpoint, "params": json.loads(params), "at": fetched_at, "sha": sha, "body": json.loads(body)}
        )
    problems += [f"receipt {sha[:12]} named by the model is not in the database" for sha in sorted(wanted - seen)]
    return found, problems


def info_records(data) -> list[dict]:
    values = data if isinstance(data, list) else list((data or {}).values())
    flat = []
    for value in values:
        flat.extend(value if isinstance(value, list) else [value])
    return [r for r in flat if isinstance(r, dict) and "id" in r]


def assets_from(bodies: list[dict], cfg: dict) -> dict[int, dict]:
    """id -> {status, added, tags, platform slug}. An id listed under two statuses keeps the first, in config order."""
    api = cfg["api"]
    field = cfg["share"]["birth_field"]
    by_status = defaultdict(list)
    info: dict[int, dict] = {}
    for item in sorted(bodies, key=lambda b: b["at"]):
        if item["endpoint"] == api["map"]["path"]:
            by_status[item["params"].get("listing_status")].append(item)
        elif item["endpoint"] == api["info"]["path"]:
            for record in info_records(item["body"].get("data")):
                info[int(record["id"])] = record
    assets: dict[int, dict] = {}
    for status in api["map"]["listing_statuses"]:
        for page in sorted(by_status[status], key=lambda b: int(b["params"].get("start", 1))):
            for row in page["body"].get("data") or []:
                if row["id"] in assets:
                    continue
                extra = info.get(row["id"], {})
                platform = row.get("platform") or extra.get("platform")
                assets[row["id"]] = {
                    "status": status,
                    "symbol": row.get("symbol"),
                    "name": row.get("name"),
                    "added": row.get(field) or extra.get(field) or None,
                    "tags": set(extra.get("tags") or []),
                    "chain": platform.get("slug") if isinstance(platform, dict) else None,
                }
    return assets


def group_keys(asset: dict, cfg: dict) -> dict[str, str]:
    tags, chains = cfg["groups"]["tags"], cfg["groups"]["chains"]
    year, month = int(asset["added"][:4]), int(asset["added"][5:7])
    primary = next((t for t in tags["list"] if t in asset["tags"]), tags["no_tag_key"])
    chain = chains["native_key"]
    if not asset["chain"] and str(asset.get("name") or "").endswith(tuple(chains["derivatives_name_suffixes"])):
        chain = chains["derivatives_key"]
    if asset["chain"]:
        chain = asset["chain"] if asset["chain"] in {c["slug"] for c in chains["list"]} else chains["other_key"]
    return {"quarter": f"{year}-q{(month + 2) // 3}", "tag": slug(primary), "chain": slug(chain)}


def wilson_bounds(k: int, n: int, level: float) -> tuple[float, float]:
    z = NormalDist().inv_cdf((1 + level) / 2)
    p, z2 = k / n, z * z
    middle = p + z2 / (2 * n)
    spread = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    low, high = (middle - spread) / (1 + z2 / n), (middle + spread) / (1 + z2 / n)
    return max(0.0, min(p, low)), min(1.0, max(p, high))


def tally(assets: dict[int, dict], cfg: dict) -> dict:
    """Counts and shares: {"by_status", "excluded", "no_birth", "overall", "groups": {dimension: {key: row}}}."""
    share_cfg = cfg["share"]
    excluded = set(share_cfg["excluded_statuses"])
    out = {"by_status": defaultdict(int), "excluded": defaultdict(int), "no_birth": defaultdict(int)}
    overall = [0, 0]
    groups = {d: defaultdict(lambda: [0, 0]) for d in DIMENSIONS}
    for asset in assets.values():
        out["by_status"][asset["status"]] += 1
        if asset["status"] in excluded:
            out["excluded"][asset["status"]] += 1
            continue
        if not asset["added"]:
            out["no_birth"][asset["status"]] += 1
            continue
        hit = int(asset["status"] == share_cfg["inactive_status"])
        overall[0] += hit
        overall[1] += 1
        for dimension, key in group_keys(asset, cfg).items():
            groups[dimension][key][0] += hit
            groups[dimension][key][1] += 1
    level, floor = cfg["definitions"]["confidence_level"], share_cfg["min_n_per_group"]

    def row(inactive: int, n: int) -> dict:
        if n < max(1, floor):
            return {"n": n, "inactive": inactive, "share": None, "lower": None, "upper": None}
        lower, upper = wilson_bounds(inactive, n, level)
        return {"n": n, "inactive": inactive, "share": inactive / n, "lower": lower, "upper": upper}

    out["overall"] = row(*overall)
    out["groups"] = {d: {k: row(*v) for k, v in rows.items()} for d, rows in groups.items()}
    return out


def chi2_one_df(a: dict, b: dict) -> float:
    pooled = (a["inactive"] + b["inactive"]) / (a["n"] + b["n"])
    gap = a["inactive"] / a["n"] - b["inactive"] / b["n"]
    return gap * gap / (pooled * (1 - pooled) * (1 / a["n"] + 1 / b["n"]))


class Comparison:
    def __init__(self):
        self.checked, self.differences = 0, []

    def same(self, where: str, published, recomputed) -> None:
        self.checked += 1
        if isinstance(published, float) or isinstance(recomputed, float):
            equal = published is not None and recomputed is not None and abs(published - recomputed) <= TOLERANCE
        else:
            equal = published == recomputed
        if not equal:
            self.differences.append(f"{where}: model {published!r}, recomputed {recomputed!r}")


def fate_rows(bodies: list[dict], assets: dict[int, dict], cfg: dict) -> dict[str, dict]:
    """date -> {sha, n, active, inactive, untracked, unknown, still_top}: each historical top list counted again
    against today's map statuses and the latest `listings/latest` ranks (PRD K8)."""
    api = cfg["api"]
    top = api["listings_historical"]["limit"]
    latest = [b for b in bodies if b["endpoint"] == api["listings_latest"]["path"]]
    ranks = {}
    if latest:
        ranks = {r["id"]: r.get("cmc_rank") for r in max(latest, key=lambda b: b["at"])["body"].get("data") or []}
    rows = {}
    for item in sorted(bodies, key=lambda b: b["at"]):
        if item["endpoint"] != api["listings_historical"]["path"]:
            continue
        listed = [r for r in item["body"].get("data") or [] if isinstance(r.get("id"), int)]
        listed.sort(key=lambda r: (r["cmc_rank"] if isinstance(r.get("cmc_rank"), int) else math.inf, r["id"]))
        row = {"sha": item["sha"], "n": 0, "active": 0, "inactive": 0, "untracked": 0, "unknown": 0, "still_top": 0}
        for listing in listed[:top]:
            status = assets.get(listing["id"], {}).get("status")
            status = status if status in ("active", "inactive", "untracked") else "unknown"
            row["n"] += 1
            row[status] += 1
            rank = ranks.get(listing["id"])
            row["still_top"] += int(status == "active" and rank is not None and rank <= top)
        rows[item["params"]["date"]] = row
    return rows


def compare_fate(model: dict, rows: dict[str, dict], cfg: dict, result: Comparison) -> None:
    """The fate finding: its counts again, and that it is the oldest row with at least `findings.fate_min_n` assets."""
    found = model.get("fate_finding")
    if not found:
        return
    again = rows.get(found["date"])
    if again is None:
        result.same(f"fate_finding.{found['date']} listing", "present", "missing")
        return
    result.same("fate_finding.receipt", found.get("receipt"), again["sha"])
    for name in ("n", "active", "inactive", "untracked", "unknown", "still_top"):
        result.same(f"fate_finding.{name}", found[name], again[name])
    least = cfg["findings"]["fate_min_n"]
    oldest = min((day for day, row in rows.items() if row["n"] >= least), default=None)
    result.same("fate_finding.date is the oldest full list", found["date"], oldest)


def census(assets: dict[int, dict], cfg: dict) -> dict:
    """{"overall": row, "years": {year: row}, "no_year": {status: n}}; a row is {by_status, n, active, share, ...}."""
    statuses, active = cfg["api"]["map"]["listing_statuses"], cfg["census"]["active_status"]
    level, floor = cfg["census"]["confidence_level"], cfg["census"]["min_n_per_year"]
    overall, no_year, years = defaultdict(int), defaultdict(int), defaultdict(lambda: defaultdict(int))
    for asset in assets.values():
        overall[asset["status"]] += 1
        if asset["added"]:
            years[int(asset["added"][:4])][asset["status"]] += 1
        else:
            no_year[asset["status"]] += 1

    def row(counts: dict, least: int) -> dict:
        n, k = sum(counts[s] for s in statuses), counts[active]
        out = {"by_status": {s: counts[s] for s in statuses}, "n": n, "active": k}
        if n < max(1, least):
            return {**out, "share": None, "lower": None, "upper": None}
        lower, upper = wilson_bounds(k, n, level)
        return {**out, "share": k / n, "lower": lower, "upper": upper}

    return {
        "overall": row(overall, 1),
        "years": {y: row(c, floor) for y, c in years.items()},
        "no_year": {s: no_year[s] for s in statuses},
    }


def compare_census(model: dict, recount: dict, result: Comparison) -> None:
    if "census" not in model:  # a model older than schema 6 (ADR 0025)
        result.same("census", "present", "missing")
        return
    published = model["census"]
    fields = ("n", "active", "share", "lower", "upper")
    result.same("census.no_year", dict(published["no_year"]), recount["no_year"])
    rows = [("overall", published["overall"], recount["overall"])]
    years = {row["year"]: row for row in published["years"]}
    result.same("census.years keys", sorted(years), sorted(recount["years"]))
    rows += [(str(y), years[y], recount["years"][y]) for y in sorted(set(years) & set(recount["years"]))]
    for where, mine, again in rows:
        result.same(f"census.{where}.by_status", dict(mine["by_status"]), again["by_status"])
        for name in fields:
            result.same(f"census.{where}.{name}", mine[name], again[name])


def compare(model: dict, counts: dict, cfg: dict) -> Comparison:
    result = Comparison()
    for status, n in model["counts"]["by_status"].items():
        result.same(f"counts.by_status.{status}", n, counts["by_status"].get(status, 0))
    share = model["share"]
    for status, n in share["excluded"].items():
        result.same(f"share.excluded.{status}", n, counts["excluded"].get(status, 0))
    result.same("share.no_birth", dict(share["no_birth"]), dict(counts["no_birth"]))
    fields = ("n", "inactive", "share", "lower", "upper")
    for name in fields:
        result.same(f"share.overall.{name}", share["overall"][name], counts["overall"][name])
    for dimension in DIMENSIONS:
        published = {row["key"]: row for row in share["groups"][dimension]}
        result.same(f"share.groups.{dimension} keys", sorted(published), sorted(counts["groups"][dimension]))
        for key in sorted(set(published) & set(counts["groups"][dimension])):
            for name in fields:
                where = f"share.groups.{dimension}.{key}.{name}"
                result.same(where, published[key][name], counts["groups"][dimension][key][name])
    rule = cfg["findings"]
    for found in model["findings"]:
        sides = [counts["groups"][found["dimension"]].get(side["key"]) for side in found["groups"]]
        if None in sides:
            result.same(f"findings.{found['id']} groups", "present", "missing")
            continue
        a, b = sides
        for side, again in zip(found["groups"], sides, strict=True):
            for name in fields:
                result.same(f"findings.{found['id']}.{side['key']}.{name}", side[name], again[name])
        result.same(
            f"findings.{found['id']}.diff_points", found["diff_points"], round((a["share"] - b["share"]) * 100, 2)
        )
        result.same(f"findings.{found['id']}.statistic", found["test"]["statistic"], round(chi2_one_df(a, b), 6))
        apart = a["upper"] < b["lower"] or b["upper"] < a["lower"]
        meets = (
            min(a["n"], b["n"]) >= rule["min_n_per_group"]
            and abs(a["share"] - b["share"]) * 100 >= rule["min_diff_points"]
            and (apart or not rule["require_non_overlapping_ci"])
        )
        result.same(f"findings.{found['id']} meets the rule", True, meets)
    return result


def run(cfg: dict, model: dict, database: Path, raw_dir: Path) -> dict:
    if model.get("source", {}).get("kind") != "store":
        raise InputError("the model was not computed from stored responses (source.kind is not 'store')")
    if not (cfg["groups"]["tags"]["frozen"] and cfg["groups"]["chains"]["frozen"]):
        raise InputError("groups are not frozen in config; the recount needs the frozen tag and chain lists")
    wanted = set(model["source"]["data_receipts"])
    bodies, problems = read_bodies(database, raw_dir, wanted)
    assets = assets_from(bodies, cfg)
    result = compare(model, tally(assets, cfg), cfg)
    compare_fate(model, fate_rows(bodies, assets, cfg), cfg, result)
    compare_census(model, census(assets, cfg), result)
    from tools import recompute_years  # year findings and symbols (ADR 0029), kept in their own file

    recompute_years.compare(model, assets, cfg, result)
    return {
        "snapshot_at": model["snapshot_at"],
        "receipts": len(wanted),
        "bodies_checked": len(bodies),
        "numbers_checked": result.checked,
        "findings": len(model["findings"])
        + int(bool(model.get("fate_finding")))
        + len(model.get("year_findings", {}).get("findings", [])),
        "differences": problems + result.differences,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--database", default=None)
    parser.add_argument("--raw-dir", default=None)
    parser.add_argument("--json", default=None, help="also write the summary as JSON to this file")
    args = parser.parse_args(argv)
    try:
        cfg = config.load(args.config)
        paths = cfg["paths"]
        model_path = Path(args.model or ROOT / paths["model"])
        if not model_path.is_file():
            raise InputError(f"no model at {model_path}")
        model = json.loads(model_path.read_text("utf-8"))
        summary = run(
            cfg,
            model,
            Path(args.database or ROOT / paths["database"]),
            Path(args.raw_dir or ROOT / paths["raw_dir"]),
        )
    except (InputError, config.ConfigError, OSError) as exc:
        print(f"recompute: FAIL: {exc}", file=sys.stderr)
        return 2
    for line in summary["differences"]:
        print(f"recompute: DIFF {line}")
    print(
        f"recompute: snapshot {summary['snapshot_at']}: {summary['bodies_checked']}/{summary['receipts']} bodies match "
        f"their receipts; {summary['numbers_checked']} numbers compared, {summary['findings']} findings; "
        f"{len(summary['differences'])} differences"
    )
    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=2) + "\n", "utf-8")
    return 1 if summary["differences"] else 0


if __name__ == "__main__":
    sys.exit(main())
