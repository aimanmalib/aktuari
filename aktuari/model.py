"""The site model: derived statistics only, as one JSON document the site builder renders.

`aktuari kira` will write it from the local store; `tools/make_site_fixture.py` writes the offline fixture. The model
never holds per-asset rows, so it can be committed and published without republishing CoinMarketCap data in bulk.

An asset record (input) is a dict with `id`, `status`, `birth` (ISO date or time, may be None), `birth_source`,
`added` (the date the inactive share dates it by, may be None; ADR 0004) and `last` (ISO date or time of the last
data point, may be None). Durations are in months of `site.days_per_month` days.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import UTC, datetime

from aktuari import config, fate, findings, groups, share, symbols, year_findings
from aktuari.cohorts import DIMENSIONS, Grouper
from aktuari.stats.km import KMCurve, kaplan_meier

# 4: findings on inactive shares (ADR 0016); 5: fate_finding (0018); 6: census (0025); 7: year findings, symbols (0029)
SCHEMA_VERSION = 7
SOURCE_KINDS = ("store", "synthetic")


def parse_moment(text: str) -> datetime:
    """'2021-03-04', '2021-03-04T05:06:07Z' or '...07.000Z' -> aware UTC datetime."""
    value = text.strip().replace("Z", "+00:00")
    moment = datetime.fromisoformat(value)
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)


def lifetime(asset: dict, cfg: dict, snapshot: datetime) -> tuple[float | None, bool, str]:
    """(months, is_event, outcome) for one asset following the definitions in config (PRD K6). `months` is None
    when the asset is left out; `outcome` then names why ('excluded', 'no_birth', 'no_end', 'negative')."""
    status = asset.get("status")
    if status in config.get(cfg, "definitions.excluded_statuses"):
        return None, False, "excluded"
    if not asset.get("birth"):
        return None, False, "no_birth"
    birth = parse_moment(asset["birth"])
    is_event = status == config.get(cfg, "definitions.death_status")
    if is_event and not asset.get("last"):
        return None, True, "no_end"
    end = parse_moment(asset["last"]) if is_event else snapshot
    months = (end - birth).total_seconds() / 86400 / float(config.get(cfg, "site.days_per_month"))
    if months < 0:
        return None, is_event, "negative"
    return months, is_event, "used"


def durations(assets: Iterable[dict], cfg: dict, snapshot: datetime) -> tuple[list[float], list[bool], Counter]:
    """(durations in months, event flags, counts by outcome) following the definitions in config (PRD K6)."""
    times: list[float] = []
    events: list[bool] = []
    counts: Counter = Counter()
    for asset in assets:
        counts[f"status:{asset.get('status')}"] += 1
        months, is_event, outcome = lifetime(asset, cfg, snapshot)
        counts[outcome] += 1
        if months is not None:
            times.append(months)
            events.append(is_event)
    return times, events, counts


def at_risk_at(durations_months: list[float], t: float) -> int:
    """Subjects still under observation at time t (duration >= t)."""
    return sum(1 for d in durations_months if d >= t)


def summarise(curve: KMCurve, durations_months: list[float], cfg: dict) -> dict:
    """A curve reduced to what the site draws and prints."""
    rows = []
    for months in config.get(cfg, "site.life_table_months"):
        s, lo, hi = curve.at(months)
        rows.append(
            {
                "months": months,
                "at_risk": at_risk_at(durations_months, months),
                "survival": round(s, 6),
                "lower": round(lo, 6),
                "upper": round(hi, 6),
            }
        )
    median = curve.median()
    return {
        "n": curve.n,
        "events": curve.n_events,
        "confidence": curve.confidence,
        "max_months": round(max(durations_months), 4) if durations_months else 0.0,
        "points": [
            [round(t, 4), round(s, 6), round(lo, 6), round(hi, 6)]
            for t, s, lo, hi in zip(curve.times, curve.survival, curve.lower, curve.upper, strict=True)
        ],
        "table": rows,
        "horizons": [row for row in rows if row["months"] in config.get(cfg, "definitions.horizons_months")],
        "median": [None if v is None else round(v, 4) for v in median],
    }


def build(
    assets: list[dict],
    receipts: list[dict],
    cfg: dict,
    *,
    snapshot_at: str,
    source_kind: str,
    data_receipts: list[str] | None = None,
    history: list[dict] | None = None,
    current: dict | None = None,
) -> dict:
    """The full model. `receipts` are receipt dicts (see aktuari.receipts); `data_receipts` lists the SHA-256 of the
    responses the assets came from (empty for a synthetic source). `history` and `current` feed the fate table (see
    aktuari.fate); without them the model has no fate table."""
    if source_kind not in SOURCE_KINDS:
        raise ValueError(f"unknown source kind: {source_kind}")
    snapshot = parse_moment(snapshot_at)
    times, events, counts = durations(assets, cfg, snapshot)
    curve = kaplan_meier(times, events, config.get(cfg, "definitions.confidence_level"))
    statuses = config.get(cfg, "api.map.listing_statuses")
    # Tags are ranked by the share's birth date (`added`), which every status has; the frozen lists in config win.
    dated = share.dated(assets)
    grouper = Grouper.from_assets(dated, cfg, parse_moment)
    data = groups.split(assets, cfg, snapshot, grouper, lifetime)
    dimensions, skipped = {}, []
    for name in DIMENSIONS:
        dimensions[name], _ = groups.dimension(name, data[name], cfg, grouper, summarise, skipped)
    shares = share.build(dated, cfg, grouper)
    chosen = findings.select(shares["groups"], cfg, skipped)
    within_year = year_findings.build(dated, cfg, grouper, snapshot.year, skipped)
    fate_table = fate.table(history or [], current or {}, cfg)
    return {
        "schema": SCHEMA_VERSION,
        "snapshot_at": snapshot_at,
        "source": {"kind": source_kind, "data_receipts": sorted(data_receipts or [])},
        "counts": {
            "assets": sum(counts[f"status:{s}"] for s in statuses),
            "by_status": {s: counts[f"status:{s}"] for s in statuses},
            "used": counts["used"],
            "excluded": counts["excluded"],
            "no_birth": counts["no_birth"],
            "no_end": counts["no_end"],
        },
        "share": shares,
        "census": {**share.census(assets, cfg), "groups": share.census_groups(dated, cfg, grouper)},
        "year_findings": within_year,
        "symbols": symbols.build(assets, cfg),
        "overall": summarise(curve, times, cfg),
        "groups": dimensions,
        "findings": chosen,
        "tests_skipped": skipped,
        "fate": fate_table,
        "fate_finding": fate.finding(fate_table, cfg),
        "receipts": [_receipt_row(r) for r in receipts],
    }


RECEIPT_FIELDS = ("endpoint", "params", "fetched_at", "http_status", "credit_count", "error_code", "sha256", "mode")


def _receipt_row(receipt: dict) -> dict:
    return {name: receipt.get(name) for name in RECEIPT_FIELDS}


def check(model: dict) -> list[str]:
    """Shape problems in a model document; an empty list means the site builder can render it."""
    errors = []
    if model.get("schema") != SCHEMA_VERSION:
        errors.append(f"schema: expected {SCHEMA_VERSION}, got {model.get('schema')!r}")
    for key in (
        "snapshot_at",
        "source",
        "counts",
        "share",
        "census",
        "year_findings",
        "symbols",
        "overall",
        "groups",
        "findings",
        "fate",
        "fate_finding",
        "receipts",
    ):
        if key not in model:
            errors.append(f"missing key: {key}")
    if errors:
        return errors
    if model["source"].get("kind") not in SOURCE_KINDS:
        errors.append(f"source.kind: {model['source'].get('kind')!r}")
    errors.extend(share.check(model["share"]))
    errors.extend(share.check_census(model["census"]))
    errors.extend(year_findings.check(model["year_findings"]))
    errors.extend(symbols.check(model["symbols"]))
    overall = model["overall"]
    for key in ("n", "events", "points", "table", "horizons", "median", "max_months", "confidence"):
        if key not in overall:
            errors.append(f"overall: missing key {key}")
    for name in DIMENSIONS:
        if name not in model["groups"]:
            errors.append(f"groups: missing dimension {name}")
    return errors
