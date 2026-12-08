"""Recount of the year findings and the symbol counts (ADR 0029) for tools/recompute.py.

Works on the assets tools/recompute.py read from the raw bodies (its own `group_keys` and `wilson_bounds`, nothing from
the pipeline but config): every listed asset counted by year of `share.birth_field` and chain or tag group, the share
active out of all of them with its Wilson interval, every published year finding checked against the rule and its
test, the rule applied again to see that no qualifying pair is missing, and the symbol counts compared without case.
"""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

from tools.recompute import chi2_one_df, group_keys, wilson_bounds

FIELDS = ("n", "active", "share", "lower", "upper")


def year_groups(assets: dict[int, dict], cfg: dict) -> dict[str, dict[int, dict[str, dict]]]:
    """{dimension: {year: {key: row}}} with row = {n, active, share, lower, upper}."""
    statuses, active = set(cfg["api"]["map"]["listing_statuses"]), cfg["census"]["active_status"]
    level, floor = cfg["census"]["confidence_level"], cfg["census"]["min_n_per_year"]
    dimensions = cfg["year_findings"]["dimensions"]
    counts = {d: defaultdict(lambda: defaultdict(lambda: [0, 0])) for d in dimensions}
    for asset in assets.values():
        if asset["status"] not in statuses or not asset["added"]:
            continue
        keys = group_keys(asset, cfg)
        for dimension in dimensions:
            cell = counts[dimension][int(asset["added"][:4])][keys[dimension]]
            cell[0] += asset["status"] == active
            cell[1] += 1

    def row(k: int, n: int) -> dict:
        if n < max(1, floor):
            return {"n": n, "active": k, "share": None, "lower": None, "upper": None}
        lower, upper = wilson_bounds(k, n, level)
        return {"n": n, "active": k, "share": k / n, "lower": lower, "upper": upper}

    return {d: {y: {k: row(*c) for k, c in keys.items()} for y, keys in years.items()} for d, years in counts.items()}


def meets(a: dict, b: dict, rule: dict) -> bool:
    if a["share"] is None or b["share"] is None or min(a["n"], b["n"]) < rule["min_n_per_group"]:
        return False
    apart = a["upper"] < b["lower"] or b["upper"] < a["lower"]
    return abs(a["share"] - b["share"]) * 100 >= rule["min_diff_points"] and (
        apart or not rule["require_non_overlapping_ci"]
    )


def expected_ids(recount: dict, cfg: dict, skip_year) -> list[str]:
    """The finding ids the rule picks from the recount: largest gap first, a group used at most max_per_group times."""
    rule, pairs = cfg["findings"], []
    left_out = {tuple(item.split(":", 1)) for item in rule.get("exclude_groups", [])}
    for dimension, years in recount.items():
        for year, rows in years.items():
            if year == skip_year:
                continue
            kept = sorted((k, r) for k, r in rows.items() if (dimension, k) not in left_out)
            for (ka, a), (kb, b) in combinations(kept, 2):
                if meets(a, b, rule):
                    (ka, a), (kb, b) = sorted(((ka, a), (kb, b)), key=lambda kv: -kv[1]["share"])
                    gap = round((a["share"] - b["share"]) * 100, 2)
                    pairs.append((-gap, f"{year}-{dimension}-{ka}-vs-{kb}", (year, dimension), ka, kb))
    used, chosen = defaultdict(int), []
    for _, pair, where, ka, kb in sorted(pairs):
        if used[(*where, ka)] >= rule["max_per_group"] or used[(*where, kb)] >= rule["max_per_group"]:
            continue
        used[(*where, ka)] += 1
        used[(*where, kb)] += 1
        chosen.append(pair)
    order = cfg["year_findings"]["dimensions"]
    return sorted(chosen[: rule["max_count"]], key=lambda pair: order.index(pair.split("-")[1]))


def tag_coverage(assets: dict[int, dict], cfg: dict) -> dict:
    """{"statuses": {status: {n, tagged}}, "years": {year: {status: {n, tagged}}}}: tagged = a listed tag group."""
    statuses, listed = cfg["api"]["map"]["listing_statuses"], set(cfg["groups"]["tags"]["list"])
    overall = {s: {"n": 0, "tagged": 0} for s in statuses}
    years = defaultdict(lambda: {s: {"n": 0, "tagged": 0} for s in statuses})
    for asset in assets.values():
        if asset["status"] not in overall:
            continue
        tagged = bool(listed & set(asset["tags"]))
        cells = [overall[asset["status"]]]
        if asset["added"]:
            cells.append(years[int(asset["added"][:4])][asset["status"]])
        for cell in cells:
            cell["n"] += 1
            cell["tagged"] += tagged
    return {"statuses": overall, "years": dict(years)}


def compare_coverage(model: dict, assets: dict[int, dict], cfg: dict, result) -> None:
    """The tag coverage table (ADR 0037) and that no published finding has an excluded group on either side."""
    left_out = {tuple(item.split(":", 1)) for item in cfg["findings"].get("exclude_groups", [])}
    for name, found_list in (("findings", model["findings"]), ("year_findings", model["year_findings"]["findings"])):
        for found in found_list:
            sides = {(found["dimension"], side["key"]) for side in found["groups"]}
            result.same(f"{name}.{found['id']} excluded groups", [], sorted(sides & left_out))
    published = model["year_findings"].get("tag_coverage")
    if published is None:  # a model older than ADR 0037
        return
    again = tag_coverage(assets, cfg)
    result.same("tag_coverage.statuses", published["statuses"], again["statuses"])
    for row in published["years"]:
        result.same(f"tag_coverage.{row['year']}", row["statuses"], again["years"].get(row["year"]))
    result.same("tag_coverage years", [r["year"] for r in published["years"]], sorted(again["years"]))


def symbol_counts(assets: dict[int, dict], cfg: dict) -> dict:
    statuses, active = set(cfg["api"]["map"]["listing_statuses"]), cfg["census"]["active_status"]
    seen = defaultdict(lambda: [0, 0])
    for asset in assets.values():
        if asset["status"] in statuses:
            cell = seen[str(asset.get("symbol") or "").strip().upper()]
            cell[0] += 1
            cell[1] += asset["status"] == active
    return {
        "assets": sum(c[0] for c in seen.values()),
        "active": sum(c[1] for c in seen.values()),
        "unique": len(seen),
        "shared_symbols": sum(1 for c in seen.values() if c[0] > 1),
        "assets_sharing": sum(c[0] for c in seen.values() if c[0] > 1),
        "active_shared_symbols": sum(1 for c in seen.values() if c[1] > 1),
        "active_sharing_active": sum(c[1] for c in seen.values() if c[1] > 1),
        "active_sharing_any": sum(c[1] for c in seen.values() if c[0] > 1),
        "rows": {s: {"n": c[0], "active": c[1]} for s, c in seen.items()},
    }


def compare(model: dict, assets: dict[int, dict], cfg: dict, result) -> None:
    """Adds the year-finding and symbol comparisons to `result` (a tools.recompute.Comparison)."""
    if "year_findings" not in model or "symbols" not in model:  # a model older than schema 7 (ADR 0029)
        result.same("year_findings and symbols", "present", "missing")
        return
    section, recount = model["year_findings"], year_groups(assets, cfg)
    for dimension, years in section["groups"].items():
        for entry in years:
            again = recount.get(dimension, {}).get(entry["year"], {})
            result.same(
                f"year_findings.{dimension}.{entry['year']} keys",
                sorted(r["key"] for r in entry["groups"]),
                sorted(again),
            )
            for row in entry["groups"]:
                for name in FIELDS:
                    other = again.get(row["key"], {}).get(name)
                    result.same(f"year_findings.{dimension}.{entry['year']}.{row['key']}.{name}", row[name], other)
    for found in section["findings"]:
        rows = recount[found["dimension"]][found["year"]]
        a, b = (rows[side["key"]] for side in found["groups"])
        result.same(
            f"year_findings.{found['id']}.diff_points", found["diff_points"], round((a["share"] - b["share"]) * 100, 2)
        )
        flipped = [{"n": r["n"], "inactive": r["active"]} for r in (a, b)]
        result.same(
            f"year_findings.{found['id']}.statistic", found["test"]["statistic"], round(chi2_one_df(*flipped), 6)
        )
        result.same(f"year_findings.{found['id']} meets the rule", True, meets(a, b, cfg["findings"]))
    published = [f["id"] for f in section["findings"]]
    result.same("year_findings ids", published, expected_ids(recount, cfg, section["excluded_year"]))
    compare_coverage(model, assets, cfg, result)
    symbols, again = model["symbols"], symbol_counts(assets, cfg)
    for name in ("assets", "active", "unique", "shared_symbols", "assets_sharing", "active_shared_symbols"):
        result.same(f"symbols.{name}", symbols[name], again[name])
    for name in ("active_sharing_active", "active_sharing_any"):
        result.same(f"symbols.{name}", symbols[name], again[name])
    for row in symbols["top"] + symbols["spotlight"]:
        found = again["rows"].get(row["symbol"], {"n": 0, "active": 0})
        result.same(f"symbols.{row['symbol']}", {"n": row["n"], "active": row["active"]}, found)
