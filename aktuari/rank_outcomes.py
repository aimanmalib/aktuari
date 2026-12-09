"""Where the assets of one rank-band cell were 12 months later (ADR 0051).

The rank-band table (`aktuari.rank_hazard`, ADR 0038) gives, per cell (rank band x age band), the share that left the
ranking within `rank_hazard.window_months` (w). This module splits the same observations - the same walk, the same
exit rule, the same cells, no API call - into four outcomes at the end of the window:

- `gone`: it left the ranking (the event of `rank_hazard`, so this share IS the cell's rate);
- `lower`: still ranked, in a rank band below the one it held at t (larger rank numbers);
- `same`: still ranked, in the same rank band;
- `higher`: still ranked, in a rank band above it (smaller rank numbers).

"Still ranked" uses the exit rule: an asset missing from fewer than the last `life_table.exit_after_missing` (m)
snapshots of the window did not leave. Its rank at the end of the window is its rank in snapshot t+w, or, when it is
missing from t+w only, its rank in the latest of the last m snapshots it is in.

Shares are counts of observations over all observations of the cell; they add up to 1. A cell gets shares only when
it has at least `rank_hazard.min_assets` different assets, as in `rank_hazard.cells`. `by_band` pools all ages of a
rank band (the table on `/jadual-hayat/`).
"""

from __future__ import annotations

import sys
from collections import defaultdict

from aktuari import config, rank_hazard

OUTCOMES = ("gone", "lower", "same", "higher")


def end_rank(end: list[int]) -> int:
    """The rank at the end of the window: the latest ranked month of `end`; 0 when it left the ranking."""
    for rank in reversed(end):
        if rank:
            return rank
    return 0


def outcome(rank_band: int, last: int, rank_bands: list[int]) -> int:
    """The index into OUTCOMES for an asset in `rank_band` at t whose rank at the end of the window is `last`."""
    if not last:
        return 0
    after = rank_hazard.band_index(last, rank_bands)
    if after > rank_band:
        return 1
    return 2 if after == rank_band else 3


def observations(document: dict, cfg: dict) -> list[tuple[int, int, int, int]]:
    """(asset id, rank band, age band, outcome index) for every observation of `rank_hazard.observations`."""
    rank_bands = config.get(cfg, "rank_hazard.rank_bands")
    age_bands = config.get(cfg, "rank_hazard.age_bands_months")
    out = []
    for asset_id, _t, rank, age, end in rank_hazard.walk(document, cfg):
        band = rank_hazard.band_index(rank, rank_bands)
        out.append((asset_id, band, rank_hazard.band_index(age, age_bands), outcome(band, end_rank(end), rank_bands)))
    return out


def tally(obs: list[tuple[int, int, int, int]], cfg: dict) -> dict[tuple[int, int], dict]:
    """{(rank band, age band): {observations, assets, counts: [4], shares: [4] or None below min_assets}}."""
    least = config.get(cfg, "rank_hazard.min_assets")
    counts: dict[tuple[int, int], list[int]] = defaultdict(lambda: [0] * len(OUTCOMES))
    assets: dict[tuple[int, int], set[int]] = defaultdict(set)
    for asset_id, band, age, kind in obs:
        counts[(band, age)][kind] += 1
        assets[(band, age)].add(asset_id)
    out = {}
    for key, row in sorted(counts.items()):
        n = sum(row)
        shares = [c / n for c in row] if len(assets[key]) >= least else None
        out[key] = {"observations": n, "assets": len(assets[key]), "counts": row, "shares": shares}
    return out


def compute(document: dict, cfg: dict) -> dict | None:
    """{outcomes, window_months, cells: [[rank band, age band, observations, assets, counts, shares]], by_band: [[rank
    band, observations, assets, counts, shares]]}; None without a `ranks` part."""
    if not document.get("ranks", {}).get("rows"):
        return None
    obs = observations(document, cfg)
    cells = tally(obs, cfg)
    pooled = tally([(a, band, 0, kind) for a, band, _age, kind in obs], cfg)
    return {
        "outcomes": list(OUTCOMES),
        "window_months": config.get(cfg, "rank_hazard.window_months"),
        "cells": [[b, a, c["observations"], c["assets"], c["counts"], c["shares"]] for (b, a), c in cells.items()],
        "by_band": [[b, c["observations"], c["assets"], c["counts"], c["shares"]] for (b, _a), c in pooled.items()],
    }


def lookup(found: dict, band: int, age: int) -> list[float] | None:
    """The four shares of one cell; None when the cell has no number."""
    for row in found["cells"]:
        if row[0] == band and row[1] == age:
            return row[5]
    return None


def main(argv: list[str]) -> int:
    """`python3 -m aktuari.rank_outcomes <life-table JSON>`: print the outcome table as JSON."""
    import json

    if len(argv) != 1:
        print("usage: python3 -m aktuari.rank_outcomes <lifetable.json>", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as handle:
        document = json.load(handle)
    print(json.dumps(compute(document, config.load()), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
