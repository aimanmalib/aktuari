"""The share of assets inactive on CoinMarketCap, overall and per group, at the snapshot date (ADR 0004, 0013).

The map endpoint gives no date for when an asset became inactive, so the share is measured at one date (the months
an asset was ranked come from `listings/historical`, a separate table; ADR 0028). What can be measured is the share of
assets that are inactive today among those that entered the catalogue in a given quarter, or carry a given tag or
chain. Birth is `share.birth_field` (the date CoinMarketCap added the asset, read from `info`) for every
asset, so active and inactive assets are dated the same way. Statuses in `share.excluded_statuses` (untracked) are
counted on their own and stay out of every share. A group under `share.min_n_per_group` keeps its counts but no share.

The interval is the Wilson score interval at `definitions.confidence_level`, which stays inside 0..1 and behaves for
shares near 0 or 1 and small groups.

The census (ADR 0025) is the other view of the same snapshot: every listed asset counted under each of the three listing
statuses CoinMarketCap reports (active, inactive and untracked, the third added in API v1.15.0 on 10 July 2019), and the
share active out of all of them, overall and per calendar year of `census.year_field`. Untracked assets are a status
of their own there, never folded into the inactive count.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from statistics import NormalDist

from aktuari import config
from aktuari.cohorts import DIMENSIONS, Grouper


def wilson(k: int, n: int, level: float) -> tuple[float, float, float]:
    """(share, lower, upper) for k of n, with the Wilson score interval at `level`."""
    if n <= 0 or not 0 <= k <= n:
        raise ValueError(f"wilson needs 0 <= k <= n and n > 0, got k={k}, n={n}")
    if not 0 < level < 1:
        raise ValueError(f"confidence level must be between 0 and 1, got {level}")
    z = NormalDist().inv_cdf(0.5 + level / 2)
    p = k / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    # The interval always holds p; clamp rounding noise at the edges (k = 0 or k = n).
    return p, max(0.0, min(p, centre - half)), min(1.0, max(p, centre + half))


def dated(assets: list[dict]) -> list[dict]:
    """The assets with `birth` set to `added` (the `share.birth_field` date the snapshot read), for grouping by quarter
    the way this analysis dates them."""
    return [{**asset, "birth": asset.get("added")} for asset in assets]


def _row(inactive: int, n: int, cfg: dict) -> dict:
    row = {"n": n, "inactive": inactive, "share": None, "lower": None, "upper": None}
    if n > 0 and n >= config.get(cfg, "share.min_n_per_group"):
        share, lower, upper = wilson(inactive, n, config.get(cfg, "definitions.confidence_level"))
        row.update(share=round(share, 6), lower=round(lower, 6), upper=round(upper, 6))
    return row


def build(assets: list[dict], cfg: dict, grouper: Grouper) -> dict:
    """The share section of the model. `assets` must already be dated (see `dated`)."""
    excluded = set(config.get(cfg, "share.excluded_statuses"))
    inactive_status = config.get(cfg, "share.inactive_status")
    counts: Counter = Counter()
    tally: dict[str, dict[str, list[int]]] = {d: defaultdict(lambda: [0, 0]) for d in DIMENSIONS}
    for asset in assets:
        status = asset.get("status")
        if status in excluded:
            counts[f"excluded:{status}"] += 1
            continue
        if not asset.get("birth"):
            counts[f"no_birth:{status}"] += 1
            continue
        is_inactive = status == inactive_status
        counts["n"] += 1
        counts["inactive"] += is_inactive
        for dimension, key in grouper.keys(asset).items():
            if key is not None:
                tally[dimension][key][0] += is_inactive
                tally[dimension][key][1] += 1
    groups = {}
    for dimension in DIMENSIONS:
        rows = []
        for key in grouper.order(dimension, tally[dimension]):
            inactive, n = tally[dimension][key]
            rows.append({"key": key, "label": grouper.label(dimension, key), **_row(inactive, n, cfg)})
        groups[dimension] = rows
    overall = _row(counts["inactive"], counts["n"], cfg)
    return {
        "birth_field": config.get(cfg, "share.birth_field"),
        "confidence": config.get(cfg, "definitions.confidence_level"),
        "min_n": config.get(cfg, "share.min_n_per_group"),
        "overall": overall,
        "excluded": {s: counts[f"excluded:{s}"] for s in sorted(excluded)},
        "no_birth": {k.split(":", 1)[1]: v for k, v in sorted(counts.items()) if k.startswith("no_birth:")},
        "groups": groups,
    }


def _census_row(by_status: Counter, statuses: list[str], cfg: dict, floor: int) -> dict:
    n = sum(by_status[s] for s in statuses)
    active = by_status[config.get(cfg, "census.active_status")]
    row = {"by_status": {s: by_status[s] for s in statuses}, "n": n, "active": active}
    row.update(share=None, lower=None, upper=None)
    if n > 0 and n >= floor:
        p, lower, upper = wilson(active, n, config.get(cfg, "census.confidence_level"))
        row.update(share=round(p, 6), lower=round(lower, 6), upper=round(upper, 6))
    return row


def census(assets: list[dict], cfg: dict) -> dict:
    """Counts by listing status and the share active out of all listed assets, overall and per year added (ADR 0025).
    `assets` carry `status` and `added` (the `share.birth_field` date). An asset with a status outside
    `api.map.listing_statuses` is counted under `other_status` only; one without a date counts overall and under
    `no_year`."""
    year_field = config.get(cfg, "census.year_field")
    if year_field != config.get(cfg, "share.birth_field"):
        raise ValueError(f"census.year_field {year_field!r} must be share.birth_field: assets carry only that date")
    statuses = list(config.get(cfg, "api.map.listing_statuses"))
    if config.get(cfg, "census.active_status") not in statuses:
        raise ValueError("census.active_status is not one of api.map.listing_statuses")
    overall: Counter = Counter()
    no_year: Counter = Counter()
    other: Counter = Counter()
    years: dict[int, Counter] = defaultdict(Counter)
    for asset in assets:
        status = asset.get("status")
        if status not in statuses:
            other[str(status)] += 1
            continue
        overall[status] += 1
        added = asset.get("added")
        if added:
            years[int(str(added)[:4])][status] += 1
        else:
            no_year[status] += 1
    floor = config.get(cfg, "census.min_n_per_year")
    return {
        "statuses": statuses,
        "active_status": config.get(cfg, "census.active_status"),
        "year_field": year_field,
        "confidence": config.get(cfg, "census.confidence_level"),
        "min_n": floor,
        "overall": _census_row(overall, statuses, cfg, 1),
        "years": [{"year": y, **_census_row(years[y], statuses, cfg, floor)} for y in sorted(years)],
        "no_year": {s: no_year[s] for s in statuses},
        "other_status": dict(sorted(other.items())),
    }


def census_groups(assets: list[dict], cfg: dict, grouper: Grouper) -> dict:
    """The census share (active out of every listed status) per group of every dimension but the quarter, which the
    census years already cover (ADR 0044). `assets` must already be dated (see `dated`); groups below
    census.min_n_per_year get counts but no share."""
    statuses = list(config.get(cfg, "api.map.listing_statuses"))
    floor = config.get(cfg, "census.min_n_per_year")
    dimensions = [d for d in DIMENSIONS if d != "quarter"]
    tally: dict[str, dict[str, Counter]] = {d: defaultdict(Counter) for d in dimensions}
    for asset in assets:
        status = asset.get("status")
        if status not in statuses:
            continue
        keys = grouper.keys(asset)
        for dimension in dimensions:
            if keys.get(dimension) is not None:
                tally[dimension][keys[dimension]][status] += 1
    return {
        d: [
            {"key": k, "label": grouper.label(d, k), **_census_row(tally[d][k], statuses, cfg, floor)}
            for k in grouper.order(d, tally[d])
        ]
        for d in dimensions
    }


def check_census(section: dict) -> list[str]:
    """Shape problems in the census section; empty means it can be rendered."""
    errors = [f"census: missing key {k}" for k in ("statuses", "overall", "years", "no_year") if k not in section]
    if errors:
        return errors
    total = section["overall"]["n"]
    counted = sum(row["n"] for row in section["years"]) + sum(section["no_year"].values())
    if counted != total:
        errors.append(f"census: years and no_year add up to {counted}, overall is {total}")
    return errors


def check(section: dict) -> list[str]:
    """Shape problems in the share section; empty means it can be rendered."""
    errors = []
    for key in ("birth_field", "confidence", "min_n", "overall", "excluded", "no_birth", "groups"):
        if key not in section:
            errors.append(f"share: missing key {key}")
    for dimension in DIMENSIONS:
        if dimension not in section.get("groups", {}):
            errors.append(f"share: missing dimension {dimension}")
    return errors
