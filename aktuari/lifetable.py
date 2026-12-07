"""Life table from the monthly rankings (ADR 0031): how long an asset stays in CoinMarketCap's monthly ranking.

The rankings store (ADR 0028) holds `listings/historical` for the first day of every month since 2013 at full depth.
An asset is ranked in month m when its id is in the snapshot for m. From the months an asset is ranked:

- entry = its first ranked month;
- exit = the month after its last ranked month, counted only when it is missing from the last `exit_after_missing`
  snapshots; otherwise it is still ranked and censored at the last snapshot;
- months in between where it is missing are ignored; assets missing for at least `gap_report_months` months in a row
  between two ranked months are counted and reported;
- assets in the first snapshot entered on or before it, so they are left out of the curves when
  `exclude_first_snapshot` is set (counted and reported).

Duration = months from entry to exit (or to the last snapshot, inclusive), so S(24) is the share still ranked two
years after entering. Curves, Greenwood log-log bands and medians come from `aktuari.stats.km`; chain comparisons
within one entry year are in `aktuari.lifetable_compare`.

Reading 243 gzip bodies takes over a minute, so each asset's spell is kept in the output (`assets`) together with
the SHA-256 of every body it was read from; when the stored bodies are the same, the next run reuses the spells.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple

from aktuari import config, rankings
from aktuari.stats.km import KMCurve, kaplan_meier

SCHEMA = 1


class Spell(NamedTuple):
    """One asset in the rankings: indexes into the snapshot dates, months ranked, longest gap in months."""

    asset_id: int
    first: int
    last: int
    ranked: int
    gap: int


def ranked_bodies(store, cfg: dict) -> list:
    """Receipts of the newest stored HTTP 200 page per (date, start) at the configured limit."""
    api = config.get(cfg, "api.rankings")
    newest: dict[tuple[str, int], object] = {}
    for receipt in store.receipts(api["path"]):
        params = receipt.params
        if receipt.http_status != 200 or receipt.error_code or "date" not in params:
            continue
        if str(params.get("limit")) != str(api["limit"]):
            continue
        key = (str(params["date"]), int(params.get("start", 1)))
        if key not in newest or receipt.fetched_at > newest[key].fetched_at:
            newest[key] = receipt
    return [newest[key] for key in sorted(newest)]


def ranked_months(store, cfg: dict, receipts: list) -> dict[int, set[int]]:
    """{asset id: indexes of the snapshot dates it is ranked in}, read from the stored bodies."""
    index = {day: i for i, day in enumerate(rankings.month_dates(cfg))}
    months: dict[int, set[int]] = defaultdict(set)
    for receipt in receipts:
        day = str(receipt.params["date"])
        if day not in index:
            continue
        body = json.loads(store.read_raw(receipt).decode("utf-8"))
        for row in body.get("data") or []:
            if isinstance(row, dict) and isinstance(row.get("id"), int):
                months[row["id"]].add(index[day])
    return months


def spells(months: dict[int, set[int]]) -> list[Spell]:
    """One spell per asset, sorted by id."""
    out = []
    for asset_id in sorted(months):
        ranked = sorted(months[asset_id])
        gap = max((b - a - 1 for a, b in zip(ranked, ranked[1:], strict=False)), default=0)
        out.append(Spell(asset_id, ranked[0], ranked[-1], len(ranked), gap))
    return out


def outcome(spell: Spell, last_index: int, cfg: dict) -> tuple[int, bool]:
    """(duration in months, exited). Exited only when missing from the last `exit_after_missing` snapshots."""
    exited = spell.last <= last_index - config.get(cfg, "life_table.exit_after_missing")
    end = spell.last if exited else last_index
    return end - spell.first + 1, exited


def per(value: float, cfg: dict) -> int:
    return round(value * config.get(cfg, "life_table.per"))


def horizons(curve: KMCurve, durations: list[int], cfg: dict) -> list[dict]:
    """Per-1,000 still ranked at each configured horizon, where enough assets are still at risk."""
    rows = []
    for months in config.get(cfg, "life_table.horizons_months"):
        at_risk = sum(1 for d in durations if d >= months)
        if at_risk < config.get(cfg, "life_table.min_at_risk"):
            continue
        s, lo, hi = curve.at(months)
        rows.append(
            {
                "months": months,
                "per": per(s, cfg),
                "lo": per(lo, cfg),
                "hi": per(hi, cfg),
                "s": round(s, 6),
                "at_risk": at_risk,
            }
        )
    return rows


def median(curve: KMCurve) -> dict | None:
    m, lo, hi = curve.median()
    if m is None:
        return None
    return {"months": int(m), "lo": None if lo is None else int(lo), "hi": None if hi is None else int(hi)}


def points(curve: KMCurve, cfg: dict, until: int) -> list[list]:
    """[months, per 1,000, lower, upper] every `curve_step_months` from 0 to `until`, for the chart."""
    step = config.get(cfg, "life_table.curve_step_months")
    out = []
    for months in range(0, until + 1, step):
        s, lo, hi = curve.at(months)
        out.append([months, per(s, cfg), per(lo, cfg), per(hi, cfg)])
    return out


def cohort(durations: list[int], exited: list[bool], cfg: dict) -> dict:
    """Curve summary for one group of assets."""
    curve = kaplan_meier(durations, exited, confidence=config.get(cfg, "definitions.confidence_level"))
    shown = [d for d in durations if d >= 0]
    reach = max(
        (
            m
            for m in range(max(shown) + 1)
            if sum(1 for d in shown if d >= m) >= config.get(cfg, "life_table.min_at_risk")
        ),
        default=0,
    )
    return {
        "n": len(durations),
        "exited": sum(exited),
        "still_ranked": len(durations) - sum(exited),
        "horizons": horizons(curve, durations, cfg),
        "median": median(curve),
        "curve": points(curve, cfg, reach),
    }


def hazard(durations: list[int], exited: list[bool]) -> list[dict]:
    """Exits per year of age: of the assets still ranked at the start of age year k, the share that left within it."""
    rows = []
    for year in range(0, max(durations) // 12 + 1):
        start, end = 12 * year, 12 * (year + 1)
        at_risk = sum(1 for d in durations if d > start)
        if not at_risk:
            break
        left = sum(1 for d, e in zip(durations, exited, strict=True) if e and start < d <= end)
        rows.append({"age_year": year + 1, "at_risk": at_risk, "exited": left, "rate": round(left / at_risk, 6)})
    return rows


def status_split(spell_by_id: dict[int, Spell], catalogue: dict) -> dict:
    """Per listing status today: how many were ever in a monthly ranking and how many never were."""
    fields = catalogue["fields"]
    at_id, at_status = fields.index("id"), fields.index("status")
    out: dict[str, Counter] = defaultdict(Counter)
    for row in catalogue["rows"]:
        out[row[at_status]]["ever" if row[at_id] in spell_by_id else "never"] += 1
    return {
        status: {"listed": c["ever"] + c["never"], "ever": c["ever"], "never": c["never"]}
        for status, c in sorted(out.items())
    }


def build(
    spell_list: list[Spell],
    dates: list[str],
    catalogue: dict,
    cfg: dict,
    *,
    source: list[str],
    calls: list | None = None,
) -> dict:
    """The life-table document (`paths.life_table`)."""
    from aktuari import lifetable_compare

    last_index = len(dates) - 1
    first_cut = 0 if config.get(cfg, "life_table.exclude_first_snapshot") else -1
    used = [s for s in spell_list if s.first > first_cut]
    outcomes = [outcome(s, last_index, cfg) for s in used]
    durations = [d for d, _ in outcomes]
    exited = [e for _, e in outcomes]
    by_year: dict[str, tuple[list, list]] = defaultdict(lambda: ([], []))
    for s, (d, e) in zip(used, outcomes, strict=True):
        by_year[dates[s.first][:4]][0].append(d)
        by_year[dates[s.first][:4]][1].append(e)
    years = []
    for year, (d, e) in sorted(by_year.items()):
        row = {"year": year, "n": len(d)}
        if len(d) >= config.get(cfg, "life_table.min_cohort"):
            row.update(cohort(d, e, cfg))
        years.append(row)
    spell_by_id = {s.asset_id: s for s in spell_list}
    catalogue_ids = {row[catalogue["fields"].index("id")] for row in catalogue["rows"]}
    return {
        "schema": SCHEMA,
        "dates": [d[:7] for d in dates],
        "source": {
            "endpoint": config.get(cfg, "api.rankings.path"),
            "receipts": sorted(source),
            "calls": calls or [],
        },
        "rules": {
            k: config.get(cfg, f"life_table.{k}")
            for k in ("exit_after_missing", "gap_report_months", "exclude_first_snapshot", "min_cohort", "min_at_risk")
        },
        "counts": {
            "assets_ranked": len(spell_list),
            "first_snapshot": sum(1 for s in spell_list if s.first == 0),
            "on_curve": len(used),
            "exited": sum(exited),
            "still_ranked": len(used) - sum(exited),
            "ranked_now": sum(1 for s in spell_list if s.last == last_index),
            "gap_assets": sum(1 for s in spell_list if s.gap >= config.get(cfg, "life_table.gap_report_months")),
            "not_in_catalogue": sum(1 for s in spell_list if s.asset_id not in catalogue_ids),
        },
        "all": cohort(durations, exited, cfg),
        "hazard": hazard(durations, exited),
        "years": years,
        "chains": lifetable_compare.compare(used, outcomes, dates, catalogue, cfg),
        "status": status_split(spell_by_id, catalogue),
        "fields": ["id", "first", "last", "ranked", "gap"],
        "assets": [list(s) for s in spell_list],
    }


def compute(store, catalogue: dict, cfg: dict, previous: dict | None = None) -> dict:
    """Build from the store, reusing `previous` spells when it was read from exactly the same bodies."""
    receipts = ranked_bodies(store, cfg)
    dates = rankings.month_dates(cfg)
    days = {str(r.params["date"]) for r in receipts}
    missing = [d for d in dates if d not in days]
    if missing:
        raise ValueError(f"the rankings store has no page for {len(missing)} snapshot dates, first {missing[0]}")
    source = sorted(r.sha256 for r in receipts)
    if (
        previous
        and previous.get("schema") == SCHEMA
        and previous.get("source", {}).get("receipts") == source
        and previous.get("dates") == [d[:7] for d in dates]
    ):
        spell_list = [Spell(*row) for row in previous["assets"]]
    else:
        spell_list = spells(ranked_months(store, cfg, receipts))
    return build(spell_list, dates, catalogue, cfg, source=source, calls=[call_row(r) for r in receipts])


def call_row(receipt) -> dict:
    """The receipt of one page the life table was read from, as the receipts page lists it (PRD K12): metadata only,
    never the body and never the key."""
    return {
        "fetched_at": receipt.fetched_at,
        "params": dict(receipt.params),
        "http_status": receipt.http_status,
        "credit_count": receipt.credit_count,
        "mode": receipt.mode,
        "sha256": receipt.sha256,
    }


def read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return None


def check(document: dict) -> list[str]:
    """Problems that must stop the life table from being written."""
    problems = []
    counts = document.get("counts", {})
    if counts.get("on_curve", 0) <= 0:
        problems.append("life table: no asset on the curve")
    if counts.get("exited", 0) + counts.get("still_ranked", 0) != counts.get("on_curve"):
        problems.append("life table: exited + still ranked does not add up to the assets on the curve")
    if len(document.get("assets", [])) != counts.get("assets_ranked"):
        problems.append("life table: asset rows do not match the ranked count")
    return problems
