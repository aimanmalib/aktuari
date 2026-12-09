"""Leaving the ranking within a year, by rank band and age (ADR 0038).

The life table (ADR 0031) answers "how long do assets stay ranked" from the day they enter. A reader looking at one
asset today also knows where it ranks and how long it has been ranked. This module answers that question from the
same stored monthly rankings (the `ranks` part of the life-table document, ADR 0034); no API call.

One observation = one asset in one monthly snapshot t in which it is ranked:
- rank band = the band of its rank at t (`rank_hazard.rank_bands`, lower bounds; the last band is open);
- age = months since its first ranked month (t - first), put in `rank_hazard.age_bands_months` (lower bounds);
- event = it left the ranking within the next `rank_hazard.window_months` (w) months: the life table's exit rule
  (ADR 0031) applied to the snapshots t..t+w only, that is it is missing from the last `life_table.exit_after_missing`
  (m) of them (t+w-m+1 .. t+w). Months missing in between are ignored: an asset that dropped out and was back by the
  end of the window did not leave. Nothing after t+w is read, so the outcome is known on the day of snapshot t+w and
  means the same thing in the walk-forward test as in hindsight.
- an observation is used only when snapshot t+w has been seen.

Assets ranked in the first snapshot are left out (their age is unknown), as in the life table.

Per cell (rank band x age band): the rate = events / observations. The same asset is seen in many months of one cell,
so those observations are not independent; the 95% Wilson interval uses n = the number of DIFFERENT assets in the cell,
not the number of observations, which makes it wider (conservative). A cell with fewer than `rank_hazard.min_assets`
different assets gets no number.

Walk-forward (the pattern of ADR 0035): for each calendar year Y, every cell's rate is forecast from the snapshots
before the first day of Y only (each asset watched up to the last snapshot before Y, so an exit that only showed later
is not known yet, and an observation whose outcome was not known by then is not used). The forecast is compared with
the rate of the observations made in Y, scored only for years whose every outcome is known and only for cells with
enough different assets on both sides. Reported: how many (year, cell) rates fell inside the forecast's 95% interval.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict

from aktuari import config
from aktuari.share import wilson


def _bounds_ok(values: object, least: int) -> bool:
    return (
        isinstance(values, list)
        and bool(values)
        and all(isinstance(v, int) and not isinstance(v, bool) for v in values)
        and values[0] == least
        and all(a < b for a, b in zip(values, values[1:], strict=False))
    )


def config_errors(cfg: dict) -> list[str]:
    """The band lists must be ascending whole numbers starting at rank 1 and age 0."""
    block = cfg.get("rank_hazard", {})
    errors = []
    if not _bounds_ok(block.get("rank_bands"), 1):
        errors.append("rank_hazard.rank_bands must be ascending whole ranks starting at 1")
    if not _bounds_ok(block.get("age_bands_months"), 0):
        errors.append("rank_hazard.age_bands_months must be ascending whole months starting at 0")
    return errors


def band_index(value: int, lower_bounds: list[int]) -> int:
    """The index of the band whose lower bound is the largest one at or below `value`."""
    found = 0
    for i, low in enumerate(lower_bounds):
        if value >= low:
            found = i
    return found


def walk(document: dict, cfg: dict, horizon: int | None = None):
    """Yield (asset id, snapshot index t, rank at t, months since its first ranked month, ranks of t+w-m+1..t+w) for
    every ranked month whose outcome is known when the data is watched only up to snapshot `horizon` (default: the
    last snapshot). The one walk behind `observations` and `aktuari.rank_outcomes`."""
    rows = document.get("ranks", {}).get("rows") or []
    last_index = len(document["dates"]) - 1
    horizon = last_index if horizon is None else min(horizon, last_index)
    window = config.get(cfg, "rank_hazard.window_months")
    missing = config.get(cfg, "life_table.exit_after_missing")
    keep_after = 0 if config.get(cfg, "life_table.exclude_first_snapshot") else -1
    latest_t = horizon - window
    for asset_id, first, ranks in rows:
        if first <= keep_after or first > latest_t:
            continue
        for i, rank in enumerate(ranks[: latest_t - first + 1]):
            if rank:
                yield asset_id, first + i, rank, i, ranks[i + window - missing + 1 : i + window + 1]


def observations(document: dict, cfg: dict, horizon: int | None = None) -> list[tuple[int, int, int, int, bool]]:
    """(asset id, snapshot index t, rank band, age band, left within the window) for every ranked month whose outcome
    is known when the data is watched only up to snapshot `horizon` (default: the last snapshot)."""
    rank_bands = config.get(cfg, "rank_hazard.rank_bands")
    age_bands = config.get(cfg, "rank_hazard.age_bands_months")
    return [
        (asset_id, t, band_index(rank, rank_bands), band_index(age, age_bands), not any(end))
        for asset_id, t, rank, age, end in walk(document, cfg, horizon)
    ]


def cells(obs: list[tuple[int, int, int, int, bool]], cfg: dict) -> dict[tuple[int, int], dict]:
    """{(rank band, age band): {observations, events, assets, rate, lo, hi}}; rate/lo/hi None below min_assets."""
    level = config.get(cfg, "definitions.confidence_level")
    least = config.get(cfg, "rank_hazard.min_assets")
    counts: dict[tuple[int, int], list[int]] = defaultdict(lambda: [0, 0])
    assets: dict[tuple[int, int], set[int]] = defaultdict(set)
    for asset_id, _t, band, age, event in obs:
        counts[(band, age)][0] += 1
        counts[(band, age)][1] += int(event)
        assets[(band, age)].add(asset_id)
    out = {}
    for key, (n, k) in sorted(counts.items()):
        distinct = len(assets[key])
        rate = lo = hi = None
        if distinct >= least:
            rate, lo, hi = wilson(k / n * distinct, distinct, level)
        out[key] = {"observations": n, "events": k, "assets": distinct, "rate": rate, "lo": lo, "hi": hi}
    return out


def backtest(document: dict, cfg: dict) -> dict | None:
    """Walk-forward test of the cell rates per calendar year; None when no year can be scored."""
    dates = document["dates"]
    if not document.get("ranks", {}).get("rows"):
        return None
    window = config.get(cfg, "rank_hazard.window_months")
    starts: dict[str, int] = {}
    ends: dict[str, int] = {}
    for i, day in enumerate(dates):
        starts.setdefault(day[:4], i)
        ends[day[:4]] = i
    full = observations(document, cfg)
    years = []
    for year in sorted(starts):
        if starts[year] == 0 or ends[year] + window > len(dates) - 1:
            continue
        seen = cells(observations(document, cfg, horizon=starts[year] - 1), cfg)
        happened = cells([o for o in full if dates[o[1]][:4] == year], cfg)
        sides = {"below": 0, "inside": 0, "above": 0}
        rates = []
        for key, got in happened.items():
            before = seen.get(key)
            if got["rate"] is None or before is None or before["rate"] is None:
                continue
            side = "below" if got["rate"] < before["lo"] else ("above" if got["rate"] > before["hi"] else "inside")
            sides[side] += 1
            rates.append([*key, before["rate"], before["lo"], before["hi"], got["rate"], side])
        if rates:
            years.append({"year": year, "cut": dates[starts[year] - 1], "cells": len(rates), **sides, "rates": rates})
    if not years:
        return None
    total = {side: sum(y[side] for y in years) for side in ("below", "inside", "above")}
    return {"years": years, "cells": sum(total.values()), **total}


def compute(document: dict, cfg: dict) -> dict | None:
    """{window_months, rank_bands, age_bands_months, cells: [[rank band, age band, observations, events, assets,
    rate, lo, hi]], backtest}; None without a `ranks` part."""
    if not document.get("ranks", {}).get("rows"):
        return None
    table = cells(observations(document, cfg), cfg)
    return {
        "window_months": config.get(cfg, "rank_hazard.window_months"),
        "rank_bands": config.get(cfg, "rank_hazard.rank_bands"),
        "age_bands_months": config.get(cfg, "rank_hazard.age_bands_months"),
        "cells": [
            [band, age, c["observations"], c["events"], c["assets"], c["rate"], c["lo"], c["hi"]]
            for (band, age), c in table.items()
        ],
        "backtest": backtest(document, cfg),
    }


def lookup(found: dict, rank: int, age_months: int) -> dict | None:
    """The cell of an asset ranked `rank` that has been ranked for `age_months` months; None when it has no number."""
    band = band_index(rank, found["rank_bands"])
    age = band_index(age_months, found["age_bands_months"])
    for row in found["cells"]:
        if row[0] == band and row[1] == age and row[5] is not None:
            return dict(zip(("band", "age", "observations", "events", "assets", "rate", "lo", "hi"), row, strict=True))
    return None


def main(argv: list[str]) -> int:
    """`python3 -m aktuari.rank_hazard <life-table JSON>`: print the table and the walk-forward test as JSON."""
    if len(argv) != 1:
        print("usage: python3 -m aktuari.rank_hazard <lifetable.json>", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as handle:
        document = json.load(handle)
    print(json.dumps(compute(document, config.load()), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
