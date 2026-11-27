"""Fate of the top 100 (PRD K8): what became of the assets ranked at each historical snapshot.

A snapshot is `{"date": "2018-01-01", "ids": [id, ...]}` with ids in rank order, as read from
`/v1/cryptocurrency/listings/historical`. `current` maps an asset id to `{"status", "rank"}` from today's map and
listings; an id missing from it is counted as `unknown`. A snapshot read from the store carries the sha256 of its
`listings/historical` receipt, kept on its row so the row links to the call (PRD H6). `window_months` is the plan's
history limit from config (None = no limit): with a limit the table covers recent months only (PRD §5).
"""

from __future__ import annotations

from aktuari import config

OUTCOMES = ("active", "inactive", "untracked", "unknown")


def row(snapshot: dict, current: dict, top: int) -> dict:
    ids = snapshot["ids"][:top]
    counts = dict.fromkeys(OUTCOMES, 0)
    still_top = 0
    for asset_id in ids:
        now = current.get(asset_id)
        status = now["status"] if now and now.get("status") in OUTCOMES else "unknown"
        counts[status] += 1
        rank = now.get("rank") if now else None
        if status == "active" and rank is not None and rank <= top:
            still_top += 1
    out = {"date": snapshot["date"], "n": len(ids), **counts, "still_top": still_top}
    if snapshot.get("receipt"):
        out["receipt"] = snapshot["receipt"]
    return out


def table(snapshots: list[dict], current: dict, cfg: dict) -> dict | None:
    """The fate table, oldest snapshot first; None when there are no historical snapshots yet."""
    if not snapshots:
        return None
    top = config.get(cfg, "api.listings_historical.limit")
    rows = [row(s, current, top) for s in sorted(snapshots, key=lambda s: s["date"])]
    window = config.get(cfg, "api.listings_historical.plan_history_months")
    return {"top": top, "outcomes": list(OUTCOMES), "rows": rows, "window_months": window}


def finding(table: dict | None, cfg: dict) -> dict | None:
    """The fate finding (PRD K9): the oldest row with at least `findings.fate_min_n` assets, so the list it follows is
    a full top list. None while the table is cut to a plan window (PRD section 5) or no row is large enough. The
    statement is the row's counts and their definitions only."""
    if table is None or table.get("window_months") is not None:
        return None
    least = config.get(cfg, "findings.fate_min_n")
    row = next((r for r in table["rows"] if r["n"] >= least), None)
    if row is None:
        return None
    return {"id": f"fate-{row['date']}", "top": table["top"], **row}
