"""Findings within one year added (ADR 0029): the census measure, compared between groups that entered the catalogue
in the same calendar year.

The census (ADR 0025) counts every listed asset under its listing status and takes the share active out of all of
them. This module splits each year of `census.year_field` by chain group and by primary tag group (the groups of
aktuari.cohorts, the same frozen lists the share pages use) and keeps the same measure: active out of every listed
asset of that year and group, untracked included. Comparing within one year removes the label era that makes the
inactive share mostly a question of when an asset was added (ADR 0016's two findings).

Two groups of the same year and dimension qualify when each has at least `findings.min_n_per_group` assets, their 95%
Wilson intervals do not overlap (when `findings.require_non_overlapping_ci`) and the shares differ by at least
`findings.min_diff_points` points. Pairs are taken largest gap first; a group (year, dimension, key) already in
`findings.max_per_group` findings is not used again; at most `findings.max_count` are kept. Groups in
`findings.exclude_groups` are left out (ADR 0037). The snapshot's own year is
left out when `year_findings.exclude_current_year`: a listing added this year may not have market data yet. The test
is the pooled two-proportion test (aktuari.findings), on the active count.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

from aktuari import config
from aktuari.cohorts import Grouper
from aktuari.findings import TestUndefined, excluded, gap_points, qualifies, two_proportion
from aktuari.share import wilson

SIDE_FIELDS = ("key", "label", "n", "active", "share", "lower", "upper")


def _row(key: str, label: str | None, active: int, n: int, floor: int, level: float) -> dict:
    row = {"key": key, "label": label, "n": n, "active": active, "share": None, "lower": None, "upper": None}
    if n > 0 and n >= floor:
        p, lower, upper = wilson(active, n, level)
        row.update(share=round(p, 6), lower=round(lower, 6), upper=round(upper, 6))
    return row


def table(assets: list[dict], cfg: dict, grouper: Grouper) -> dict[str, list[dict]]:
    """{dimension: [{"year", "groups": [row, ...]}]} for the dimensions in `year_findings.dimensions`. `assets` are
    dated (`birth` = the `share.birth_field` date, see aktuari.share.dated) and carry every listing status."""
    statuses = set(config.get(cfg, "api.map.listing_statuses"))
    active_status = config.get(cfg, "census.active_status")
    floor = config.get(cfg, "census.min_n_per_year")
    level = config.get(cfg, "census.confidence_level")
    dimensions = list(config.get(cfg, "year_findings.dimensions"))
    tally: dict[str, dict[int, Counter]] = {d: defaultdict(Counter) for d in dimensions}
    for asset in assets:
        if asset.get("status") not in statuses or not asset.get("birth"):
            continue
        year = int(str(asset["birth"])[:4])
        keys = grouper.keys(asset)
        hit = asset["status"] == active_status
        for dimension in dimensions:
            tally[dimension][year][(keys[dimension], "n")] += 1
            tally[dimension][year][(keys[dimension], "active")] += hit
    out = {}
    for dimension in dimensions:
        years = []
        for year in sorted(tally[dimension]):
            counts = tally[dimension][year]
            present = {key for key, _ in counts}
            rows = [
                _row(key, grouper.label(dimension, key), counts[(key, "active")], counts[(key, "n")], floor, level)
                for key in grouper.order(dimension, present)
            ]
            years.append({"year": year, "groups": rows})
        out[dimension] = years
    return out


def candidates(groups: dict[str, list[dict]], cfg: dict, skip_year: int | None, skipped: list[dict]) -> list[dict]:
    """Every qualifying pair with its test, largest gap first."""
    found, left_out = [], excluded(cfg)
    for dimension, years in groups.items():
        for entry in years:
            if entry["year"] == skip_year:
                continue
            rows = [r for r in entry["groups"] if (dimension, r["key"]) not in left_out]
            for first, second in combinations(rows, 2):
                if not qualifies(first, second, cfg):
                    continue
                a, b = (first, second) if first["share"] >= second["share"] else (second, first)
                pair = f"{entry['year']}-{dimension}-{a['key']}-vs-{b['key']}"
                try:
                    test = two_proportion(
                        {"n": a["n"], "inactive": a["active"]}, {"n": b["n"], "inactive": b["active"]}
                    )
                except TestUndefined as exc:
                    skipped.append({"test": f"year-finding:{pair}", "reason": str(exc)})
                    continue
                found.append(
                    {
                        "id": pair,
                        "year": entry["year"],
                        "dimension": dimension,
                        "groups": [{k: a[k] for k in SIDE_FIELDS}, {k: b[k] for k in SIDE_FIELDS}],
                        "diff_points": gap_points(a, b, "active"),
                        "test": test,
                    }
                )
    found.sort(key=lambda f: (-f["diff_points"], f["id"]))
    return found


def select(groups: dict[str, list[dict]], cfg: dict, skip_year: int | None, skipped: list[dict]) -> list[dict]:
    limit = config.get(cfg, "findings.max_per_group")
    used: Counter = Counter()
    chosen = []
    for found in candidates(groups, cfg, skip_year, skipped):
        keys = [(found["year"], found["dimension"], side["key"]) for side in found["groups"]]
        if any(used[k] >= limit for k in keys):
            continue
        used.update(keys)
        chosen.append(found)
    chosen = chosen[: config.get(cfg, "findings.max_count")]
    # Shown in the order of `year_findings.dimensions` (chain first: `platform` is a field, tags are editorial).
    order = list(config.get(cfg, "year_findings.dimensions"))
    return sorted(chosen, key=lambda f: order.index(f["dimension"]))


def tag_coverage(assets: list[dict], cfg: dict, grouper: Grouper) -> dict:
    """How many assets of each listing status carry one of the method's listed tags (ADR 0037), overall and by year
    of `share.birth_field`: {"tags", "statuses": {status: {"n", "tagged"}}, "years": [{"year", "statuses"}]}. A
    tag group is compared with other groups only as far as tags cover the statuses alike; they do not."""
    statuses = list(config.get(cfg, "api.map.listing_statuses"))

    def blank() -> dict:
        return {s: {"n": 0, "tagged": 0} for s in statuses}

    overall, years = blank(), defaultdict(blank)
    for asset in assets:
        status = asset.get("status")
        if status not in overall:
            continue
        tagged = grouper.keys(asset)["tag"] != grouper.no_tag
        cells = [overall[status]]
        if asset.get("birth"):
            cells.append(years[int(str(asset["birth"])[:4])][status])
        for cell in cells:
            cell["n"] += 1
            cell["tagged"] += tagged
    return {
        "tags": len(grouper.tags),
        "statuses": overall,
        "years": [{"year": year, "statuses": years[year]} for year in sorted(years)],
    }


def build(assets: list[dict], cfg: dict, grouper: Grouper, snapshot_year: int, skipped: list[dict]) -> dict:
    """The year-findings section of the model. `assets` must be dated (aktuari.share.dated)."""
    skip_year = snapshot_year if config.get(cfg, "year_findings.exclude_current_year") else None
    groups = table(assets, cfg, grouper)
    pairs = sum(
        len(entry["groups"]) * (len(entry["groups"]) - 1) // 2
        for years in groups.values()
        for entry in years
        if entry["year"] != skip_year
    )
    return {
        "excluded_year": skip_year,
        "confidence": config.get(cfg, "census.confidence_level"),
        "pairs_checked": pairs,
        "groups": groups,
        "findings": select(groups, cfg, skip_year, skipped),
        "tag_coverage": tag_coverage(assets, cfg, grouper),
    }


def check(section: dict) -> list[str]:
    return [f"year_findings: missing key {k}" for k in ("groups", "findings", "pairs_checked") if k not in section]
