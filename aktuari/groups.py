"""Survival by group (PRD S3, K7, K9): one curve per birth quarter, primary tag and chain, with log-rank tests.

A group with fewer assets than `definitions.min_n_per_curve` keeps its counts but gets no curve, so the site never
draws it. Log-rank tests use the drawn groups only.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from aktuari import config
from aktuari.cohorts import DIMENSIONS, Grouper
from aktuari.stats.km import kaplan_meier
from aktuari.stats.logrank import logrank

Series = tuple[list[float], list[bool]]


def split(
    assets: list[dict], cfg: dict, snapshot: datetime, grouper: Grouper, lifetime
) -> dict[str, dict[str, Series]]:
    """dimension -> group key -> (durations, events), for the assets that enter the overall curve."""
    out: dict[str, dict[str, Series]] = {d: defaultdict(lambda: ([], [])) for d in DIMENSIONS}
    for asset in assets:
        months, is_event, _ = lifetime(asset, cfg, snapshot)
        if months is None:
            continue
        for dimension, key in grouper.keys(asset).items():
            if key is None:
                continue
            times, events = out[dimension][key]
            times.append(months)
            events.append(is_event)
    return out


def _test(series: dict[str, Series]) -> dict | None:
    if len(series) < 2 or any(not times for times, _ in series.values()):
        return None
    result = logrank(series)
    return {"statistic": round(result.statistic, 6), "df": result.df, "p": round_p(result.p_value)}


def round_p(value: float) -> float:
    """p-values keep 4 significant digits; tiny ones stay readable as 1e-300 rather than 0."""
    return float(f"{value:.4g}")


def dimension(
    name: str, data: dict[str, Series], cfg: dict, grouper: Grouper, summarise
) -> tuple[dict, dict[str, Series]]:
    """The published summary of one dimension, and the series of its drawn groups (for the findings rule)."""
    min_n = config.get(cfg, "definitions.min_n_per_curve")
    level = config.get(cfg, "definitions.confidence_level")
    drawn: dict[str, Series] = {}
    entries = []
    for key in grouper.order(name, data):
        times, events = data[key]
        entry = {"key": key, "label": grouper.label(name, key), "n": len(times), "events": sum(events)}
        if len(times) >= min_n:
            drawn[key] = (times, events)
            entry["curve"] = summarise(kaplan_meier(times, events, level), times, cfg)
            rest = _merge(series for other, series in data.items() if other != key)
            entry["vs_rest"] = _test({key: (times, events), "rest": rest}) if rest[0] else None
        else:
            entry["curve"] = None
            entry["vs_rest"] = None
        entries.append(entry)
    return {"groups": entries, "test": _test(drawn)}, drawn


def _merge(parts) -> Series:
    times: list[float] = []
    events: list[bool] = []
    for t, e in parts:
        times.extend(t)
        events.extend(e)
    return times, events
