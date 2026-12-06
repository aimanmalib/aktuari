"""Symbols shared between listed assets (ADR 0029).

CoinMarketCap identifies an asset by `id`; `symbol` is not unique. This module counts, over every listed asset of the
snapshot (all three listing statuses), how many symbols are used by more than one asset, how many assets share their
symbol with another, the same among active assets, the most shared symbols (`symbols.top_n`) and the symbols named in
`symbols.spotlight`. Symbols are compared without regard to case and surrounding spaces. Counts only: no asset rows.
"""

from __future__ import annotations

from collections import defaultdict

from aktuari import config


def normal(symbol) -> str:
    return str(symbol or "").strip().upper()


def build(assets: list[dict], cfg: dict) -> dict:
    """The symbols section of the model. `assets` carry `symbol` and `status`."""
    statuses = set(config.get(cfg, "api.map.listing_statuses"))
    active_status = config.get(cfg, "census.active_status")
    by_symbol: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for asset in assets:
        if asset.get("status") not in statuses:
            continue
        counts = by_symbol[normal(asset.get("symbol"))]
        counts[0] += 1
        counts[1] += asset["status"] == active_status
    shared = {s: c for s, c in by_symbol.items() if c[0] > 1}
    active_shared = {s: c for s, c in by_symbol.items() if c[1] > 1}

    def row(symbol: str) -> dict:
        n, active = by_symbol.get(symbol, (0, 0))
        return {"symbol": symbol, "n": n, "active": active}

    top = sorted(shared, key=lambda s: (-shared[s][0], s))[: config.get(cfg, "symbols.top_n")]
    return {
        "assets": sum(c[0] for c in by_symbol.values()),
        "active": sum(c[1] for c in by_symbol.values()),
        "unique": len(by_symbol),
        "shared_symbols": len(shared),
        "assets_sharing": sum(c[0] for c in shared.values()),
        "active_shared_symbols": len(active_shared),
        "active_sharing_active": sum(c[1] for c in active_shared.values()),
        "active_sharing_any": sum(c[1] for c in shared.values()),
        "top": [row(s) for s in top],
        "spotlight": [row(normal(s)) for s in config.get(cfg, "symbols.spotlight")],
    }


def check(section: dict) -> list[str]:
    keys = ("assets", "active", "unique", "shared_symbols", "assets_sharing", "top", "spotlight")
    return [f"symbols: missing key {k}" for k in keys if k not in section]
