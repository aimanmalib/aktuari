"""Price drawdown and leaving the ranking within a year (ADR 0045).

The rank-band table (ADR 0038) asks: of the assets at this rank and age, how many left the ranking within a year?
The stored monthly bodies (ADR 0028) also carry each ranked asset's USD price on that day, so the same question can
be asked by how far an asset trades below its own earlier high. No API call: the prices are read from the stored
bodies on the host, inside `kira`, and only the counts per cell are written to the life-table document (no price).

One observation = one observation of the rank-band table (same asset, month t, rank band, outcome: it left the
ranking within `rank_hazard.window_months` by the life table's exit rule, ADR 0031), kept only when the asset has a
price above zero at t and in at least `drawdown.min_prior_months` earlier ranked months. Its drawdown at t is
1 - price(t) / the highest price in its ranked months up to and including t; nothing after t is read. The drawdown is
put in `drawdown.bands_percent` (lower bounds in percent; the last band is open).

Per cell (rank band x drawdown band), and per drawdown band over every rank: the rate = events / observations with a
95% Wilson interval on n = different assets (`rank_hazard.cells`, so the same minimum `rank_hazard.min_assets`).

`latest` = the drawdown band of each asset ranked in the latest snapshot whose band is known: three levels, no price;
the asset page uses it for one sentence. The part is reused when the stored bodies and the settings are the same.
"""

from __future__ import annotations

from collections import defaultdict

from aktuari import config, rank_hazard

FIELDS = ["rank_band", "drawdown_band", "observations", "events", "assets", "rate", "lo", "hi"]


def config_errors(cfg: dict) -> list[str]:
    """`drawdown.bands_percent` = ascending whole percents from 0 below 100; `min_prior_months` a positive integer."""
    block = cfg.get("drawdown", {})
    errors = []
    bands = block.get("bands_percent")
    if not rank_hazard._bounds_ok(bands, 0) or bands[-1] >= 100:
        errors.append("drawdown.bands_percent must be ascending whole percents starting at 0 and below 100")
    least = block.get("min_prior_months")
    if not isinstance(least, int) or isinstance(least, bool) or least < 1:
        errors.append("drawdown.min_prior_months must be a whole number of months, at least 1")
    return errors


def settings(cfg: dict) -> dict:
    """Every setting the part depends on; a stored part with other settings is computed again."""
    keys = ("drawdown.bands_percent", "drawdown.min_prior_months", "rank_hazard.rank_bands",
            "rank_hazard.window_months", "rank_hazard.min_assets", "life_table.exit_after_missing",
            "life_table.exclude_first_snapshot", "definitions.confidence_level")  # fmt: skip
    return {key: config.get(cfg, key) for key in keys}


def bands_at(prices: dict[int, float], cfg: dict) -> dict[int, int]:
    """{snapshot index: drawdown band} for one asset's {snapshot index: price}: the drawdown from the highest price
    up to and including that month, given only after `min_prior_months` earlier months with a price."""
    bounds = config.get(cfg, "drawdown.bands_percent")
    least = config.get(cfg, "drawdown.min_prior_months")
    peak, seen, out = 0.0, 0, {}
    for t in sorted(prices):
        price = prices[t]
        if price <= 0:
            continue
        peak = max(peak, price)
        if seen >= least:
            out[t] = rank_hazard.band_index(round((1 - price / peak) * 100, 9), bounds)  # 90.0, not 89.999...
        seen += 1
    return out


def read_prices(store, receipts: list, dates: list[str]) -> dict[int, dict[int, float]]:
    """{asset id: {snapshot index: USD price}} from the stored bodies (the row with the best rank when an id appears
    twice in one month; rows without a positive price are left out)."""
    from aktuari.rank_history import snapshot_rows

    best: dict[tuple[int, int], int] = {}
    out: dict[int, dict[int, float]] = defaultdict(dict)
    for at, row, rank in snapshot_rows(store, receipts, dates):
        price = ((row.get("quote") or {}).get("USD") or {}).get("price")
        if not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0:
            continue
        key = (row["id"], at)
        if key not in best or rank < best[key]:
            best[key] = rank
            out[row["id"]][at] = float(price)
    return out


def table(document: dict, prices: dict[int, dict[int, float]], cfg: dict) -> dict:
    """The `drawdown` part from a life-table document with its `ranks` part and the prices read from its bodies."""
    bands = {asset_id: bands_at(series, cfg) for asset_id, series in prices.items()}
    obs = []
    for asset_id, t, rank_band, _age, event in rank_hazard.observations(document, cfg):
        band = bands.get(asset_id, {}).get(t)
        if band is not None:
            obs.append((asset_id, t, rank_band, band, event))
    by_rank = rank_hazard.cells(obs, cfg)
    every = rank_hazard.cells([(a, t, 0, band, e) for a, t, _r, band, e in obs], cfg)
    last = len(document["dates"]) - 1
    latest = sorted([asset_id, found[last]] for asset_id, found in bands.items() if last in found)
    return {
        "settings": settings(cfg),
        "fields": FIELDS,
        "observations": len(obs),
        "cells": [[r, d, *(c[k] for k in FIELDS[2:])] for (r, d), c in by_rank.items()],
        "every": [[-1, d, *(c[k] for k in FIELDS[2:])] for (_r, d), c in every.items()],
        "latest": latest,
    }


def compute(store, cfg: dict, document: dict, previous: dict | None = None) -> dict | None:
    """The `drawdown` part for a life-table `document` that has a `ranks` part; reused from `previous` when that was
    read from the same bodies with the same settings. None without ranks."""
    if not document.get("ranks", {}).get("rows"):
        return None
    old = (previous or {}).get("drawdown")
    if (
        old
        and previous.get("source", {}).get("receipts") == document["source"]["receipts"]
        and previous.get("dates") == document["dates"]
        and old.get("settings") == settings(cfg)
    ):
        return old
    from aktuari import lifetable, rankings

    receipts = lifetable.ranked_bodies(store, cfg)
    return table(document, read_prices(store, receipts, rankings.month_dates(cfg)), cfg)  # as the ranks part


def latest_bands(part: dict) -> dict[int, int]:
    """{asset id: drawdown band in the latest snapshot}."""
    return {asset_id: band for asset_id, band in part.get("latest", [])}


def lookup(part: dict, band: int | None, rank: int, rank_bands: list[int]) -> dict | None:
    """The cell of an asset ranked `rank` in the latest snapshot with drawdown band `band` there (`latest_bands`);
    None when the asset has no band or the cell has no number."""
    if band is None:
        return None
    rank_band = rank_hazard.band_index(rank, rank_bands)
    for row in part["cells"]:
        if row[0] == rank_band and row[1] == band and row[5] is not None:
            return dict(zip(FIELDS, row, strict=True))
    return None
