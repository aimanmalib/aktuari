"""Each asset's monthly rank, and the chance an asset of its age leaves the ranking within a year (ADR 0034).

The monthly rankings (ADR 0028) already give the life table each asset's spell (`aktuari.lifetable`). The same stored
bodies also carry `cmc_rank`, so the life-table document gets one more part, `ranks`: per asset, its rank in every
month from its first to its last ranked month, 0 where it is missing from that month's snapshot. No new API call;
like the spells, the ranks are reused when the stored bodies are the same (same SHA-256 list).

From the ranks: the highest rank and its month, the rank in the latest snapshot, the last ranked month and rank.

The chance of leaving within `rank_chart.exit_window_months` (q) comes from the life-table spells, with the same
entry/exit rules and the same Kaplan-Meier fit (`aktuari.stats.km`). An asset ranked for `a` months has duration of
at least a, that is it survived past a - 1; it leaves within the next w months when its duration is at most
a - 1 + w. So q = 1 - S(a - 1 + w) / S(a - 1). Its 95% interval uses the Greenwood sum between the two ages
(G(a - 1 + w) - G(a - 1)) on the same log-log scale as every other band. An age is given only while at least
`life_table.min_at_risk` assets are still at risk at a - 1 + w.
"""

from __future__ import annotations

import json
from collections import defaultdict

from aktuari import config, lifetable
from aktuari.stats.km import KMCurve, kaplan_meier, loglog_band, z_value


def snapshot_rows(store, receipts: list, dates: list[str]):
    """(snapshot index, row, cmc_rank) for every ranked row of the stored bodies whose date is in `dates`."""
    index = {day: i for i, day in enumerate(dates)}
    for receipt in receipts:
        day = str(receipt.params["date"])
        if day not in index:
            continue
        body = json.loads(store.read_raw(receipt).decode("utf-8"))
        for row in body.get("data") or []:
            if not isinstance(row, dict) or not isinstance(row.get("id"), int):
                continue
            rank = row.get("cmc_rank")
            if isinstance(rank, int) and rank >= 1:
                yield index[day], row, rank


def read_ranks(store, cfg: dict, receipts: list, dates: list[str]) -> dict[int, dict[int, int]]:
    """{asset id: {snapshot index: cmc_rank}} from the stored bodies (the best rank when an id appears twice)."""
    out: dict[int, dict[int, int]] = defaultdict(dict)
    for at, row, rank in snapshot_rows(store, receipts, dates):
        known = out[row["id"]].get(at)
        out[row["id"]][at] = rank if known is None else min(known, rank)
    return out


def rows(rank_map: dict[int, dict[int, int]]) -> list[list]:
    """[[id, first index, [rank or 0 for each month from first to last]]], sorted by id."""
    out = []
    for asset_id in sorted(rank_map):
        months = rank_map[asset_id]
        first, last = min(months), max(months)
        out.append([asset_id, first, [months.get(i, 0) for i in range(first, last + 1)]])
    return out


def part(rank_rows: list[list]) -> dict:
    return {"fields": ["id", "first", "ranks"], "rows": rank_rows}


def compute(store, cfg: dict, document: dict, previous: dict | None = None) -> dict:
    """The `ranks` part for a life-table `document` built from `store`; reused from `previous` when that table was
    read from the same bodies."""
    source = document["source"]["receipts"]
    if (
        previous
        and previous.get("source", {}).get("receipts") == source
        and previous.get("dates") == document["dates"]
        and previous.get("ranks")
    ):
        return previous["ranks"]
    from aktuari import rankings

    receipts = lifetable.ranked_bodies(store, cfg)
    return part(rows(read_ranks(store, cfg, receipts, rankings.month_dates(cfg))))


def check(document: dict) -> list[str]:
    """Problems with the `ranks` part (none when there is no part: the chart is then simply not drawn)."""
    ranks = document.get("ranks")
    if not ranks:
        return []
    spells = {row[0]: row for row in document.get("assets", [])}
    problems = []
    for asset_id, first, series in ranks["rows"]:
        spell = spells.get(asset_id)
        if spell is None:
            problems.append(f"ranks: asset {asset_id} has ranks but no spell")
        elif first != spell[1] or first + len(series) - 1 != spell[2] or not series[0] or not series[-1]:
            problems.append(f"ranks: asset {asset_id} does not match its spell")
        if len(problems) >= 5:
            break
    return problems


def facts(first: int, series: list[int], dates: list[str]) -> dict:
    """Highest rank and its (first) month, last ranked month and rank, months with a rank."""
    peak = min(r for r in series if r)
    at = series.index(peak)
    return {
        "peak": peak,
        "peak_month": dates[first + at],
        "last_rank": series[-1],
        "last_month": dates[first + len(series) - 1],
        "ranked_now": first + len(series) == len(dates),
    }


def _sum_at(curve: KMCurve, t: float) -> float:
    """Greenwood sum at time t (0 before the first point)."""
    i = curve._index(t)
    return 0.0 if i is None else curve.greenwood[i]


def exit_chances(document: dict, cfg: dict) -> dict[int, list]:
    """{age a in months: [q, lower, upper, at risk]} for leaving within the window, q as a share (0..1, 4 places)."""
    window = config.get(cfg, "rank_chart.exit_window_months")
    minimum = config.get(cfg, "life_table.min_at_risk")
    last_index = len(document["dates"]) - 1
    first_cut = 0 if config.get(cfg, "life_table.exclude_first_snapshot") else -1
    used = [lifetable.Spell(*row) for row in document["assets"] if row[1] > first_cut]
    if not used:
        return {}
    outcomes = [lifetable.outcome(s, last_index, cfg) for s in used]
    durations = [d for d, _ in outcomes]
    curve = kaplan_meier(
        durations, [e for _, e in outcomes], confidence=config.get(cfg, "definitions.confidence_level")
    )
    z = z_value(curve.confidence)
    out = {}
    for age in range(1, max(durations) + 1):
        start, end = age - 1, age - 1 + window
        at_risk = sum(1 for d in durations if d >= end)
        if at_risk < minimum:
            break
        s_start, s_end = curve.at(start)[0], curve.at(end)[0]
        if s_start <= 0:
            break
        kept = s_end / s_start
        lo, hi = loglog_band(kept, _sum_at(curve, end) - _sum_at(curve, start), z)
        out[age] = [round(1 - kept, 4), round(1 - hi, 4), round(1 - lo, 4), at_risk]
    return out


class History:
    """The ranks part by id, with the exit chances by age."""

    def __init__(self, document: dict, cfg: dict):
        self.dates = document["dates"]
        part_ = document.get("ranks") or {"rows": []}
        self.by_id = {row[0]: (row[1], row[2]) for row in part_["rows"]}
        self.chances = exit_chances(document, cfg) if self.by_id else {}

    def series(self, asset_id: int) -> tuple[int, list[int]] | None:
        return self.by_id.get(int(asset_id))

    def facts(self, asset_id: int) -> dict | None:
        found = self.series(asset_id)
        return None if found is None else facts(found[0], found[1], self.dates)
