"""Chains compared within one entry year of the life table (ADR 0031, PRD K9).

Assets are grouped by the year they first entered the monthly ranking and by their chain group today (the same
catalogue groups the site uses: a frozen chain list, "No token platform", "other", derivatives). Within one entry
year, every pair of groups is tested with the log-rank test when each has at least `compare.min_n` assets and at
least `min_at_risk` of them entered early enough to be watched for `compare.months` months (an entry year too recent
to reach that age is not compared). A pair is a finding only when all hold: p below `compare.p_max`, the confidence
intervals of the share still ranked at `compare.months` do not overlap, and the two shares differ by at least
`compare.min_gap_points` percentage points. Every tested pair is reported, finding or not, so a reader can see what
did not pass.
"""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

from aktuari import config
from aktuari.stats.km import kaplan_meier
from aktuari.stats.logrank import LogRankUndefined, logrank


def _rule(cfg: dict, key: str):
    return config.get(cfg, f"life_table.compare.{key}")


def compare(used: list, outcomes: list[tuple[int, bool]], dates: list[str], catalogue: dict, cfg: dict) -> dict:
    """{"tested": [pair, ...], "findings": [pair, ...]} for spells `used` and their (duration, exited) `outcomes`."""
    fields = catalogue["fields"]
    chain_of = {row[fields.index("id")]: row[fields.index("chain")] for row in catalogue["rows"]}
    skip = set(_rule(cfg, "skip_groups"))
    groups: dict[str, dict[str, tuple[list, list]]] = defaultdict(lambda: defaultdict(lambda: ([], [])))
    followed: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    months, level = _rule(cfg, "months"), config.get(cfg, "definitions.confidence_level")
    for spell, (duration, exited) in zip(used, outcomes, strict=True):
        chain = chain_of.get(spell.asset_id)
        if chain is None or chain in skip:
            continue
        year = dates[spell.first][:4]
        groups[year][chain][0].append(duration)
        groups[year][chain][1].append(exited)
        # Could this asset have been watched for `months` months, whatever happened to it?
        followed[year][chain] += len(dates) - spell.first >= months
    tested = []
    for year in sorted(groups):
        reach = config.get(cfg, "life_table.min_at_risk")
        big = sorted(
            (c for c, (d, _) in groups[year].items() if len(d) >= _rule(cfg, "min_n") and followed[year][c] >= reach),
            key=lambda c: (-len(groups[year][c][0]), c),
        )
        for a, b in combinations(big, 2):
            tested.append(_pair(year, a, b, groups[year], months, level, cfg))
    return {"tested": tested, "findings": [t for t in tested if t["finding"]]}


def _pair(year: str, a: str, b: str, by_chain: dict, months: int, level: float, cfg: dict) -> dict:
    sides = {}
    for name in (a, b):
        durations, exited = by_chain[name]
        s, lo, hi = kaplan_meier(durations, exited, confidence=level).at(months)
        sides[name] = {"group": name, "n": len(durations), "s": round(s, 6), "lo": round(lo, 6), "hi": round(hi, 6)}
    try:
        p = logrank({a: by_chain[a], b: by_chain[b]}).p_value
    except LogRankUndefined:
        p = None
    first, second = sides[a], sides[b]
    gap = abs(first["s"] - second["s"]) * 100
    apart = first["lo"] > second["hi"] or second["lo"] > first["hi"]
    finding = p is not None and p < _rule(cfg, "p_max") and apart and gap >= _rule(cfg, "min_gap_points")
    return {
        "year": year,
        "months": months,
        "a": first,
        "b": second,
        "p": p,
        "gap_points": round(gap, 2),
        "intervals_apart": apart,
        "finding": finding,
    }
