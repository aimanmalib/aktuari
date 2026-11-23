"""The share of assets inactive on CoinMarketCap, overall and per group, at the snapshot date (ADR 0004, 0013).

CoinMarketCap gives no date for when an asset became inactive, so there is no lifetime to draw. What can be measured
is the share of assets that are inactive today among those that entered the catalogue in a given quarter, or carry a
given tag or chain. Birth is `share.birth_field` (the date CoinMarketCap added the asset, read from `info`) for every
asset, so active and inactive assets are dated the same way. Statuses in `share.excluded_statuses` (untracked) are
counted on their own and stay out of every share. A group under `share.min_n_per_group` keeps its counts but no share.

The interval is the Wilson score interval at `definitions.confidence_level`, which stays inside 0..1 and behaves for
shares near 0 or 1 and small groups.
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
