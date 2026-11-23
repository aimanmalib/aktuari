"""The findings rule (PRD K9): which group comparisons the site may present as findings.

Chosen after the computation, never before: two groups of the same dimension qualify when each has at least
`findings.min_n_per_group` assets, their 95% intervals for the share still active at the comparison horizon do not
overlap (when `findings.require_non_overlapping_ci`), and the shares differ by at least `findings.min_diff_points_12m`
percentage points. Qualifying pairs are ranked by the size of the gap; at most `findings.max_count` are kept. The
statement of a finding is numbers and definitions only.
"""

from __future__ import annotations

from itertools import combinations

from aktuari import config
from aktuari.groups import Series, round_p
from aktuari.stats.logrank import LogRankUndefined, logrank

HORIZON_MONTHS = 12


def _row(entry: dict, months: int) -> dict | None:
    return next((r for r in entry["curve"]["table"] if r["months"] == months), None)


def _side(entry: dict, row: dict) -> dict:
    return {
        "key": entry["key"],
        "label": entry["label"],
        "n": entry["n"],
        "events": entry["events"],
        "survival": row["survival"],
        "lower": row["lower"],
        "upper": row["upper"],
    }


def qualifies(a: dict, b: dict, cfg: dict) -> bool:
    """`a` and `b` are life-table rows at the horizon, with the group size added as `n`."""
    rule = config.get(cfg, "findings")
    if min(a["n"], b["n"]) < rule["min_n_per_group"]:
        return False
    if abs(a["survival"] - b["survival"]) * 100 < rule["min_diff_points_12m"]:
        return False
    apart = a["upper"] < b["lower"] or b["upper"] < a["lower"]
    return apart or not rule["require_non_overlapping_ci"]


def select(
    dimensions: dict[str, dict], drawn: dict[str, dict[str, Series]], cfg: dict, skipped: list[dict] | None = None
) -> list[dict]:
    """Every qualifying comparison, largest gap first, cut to `findings.max_count`. A pair whose log-rank test does
    not exist is not a finding; it is named in `skipped`."""
    skipped = [] if skipped is None else skipped
    found = []
    for name, summary in dimensions.items():
        entries = [e for e in summary["groups"] if e["curve"] is not None]
        for first, second in combinations(entries, 2):
            ra, rb = _row(first, HORIZON_MONTHS), _row(second, HORIZON_MONTHS)
            if ra is None or rb is None:
                continue
            a, b = _side(first, ra), _side(second, rb)
            if not qualifies(a, b, cfg):
                continue
            if b["survival"] > a["survival"]:
                a, b = b, a
            pair = f"{name}-{a['key']}-vs-{b['key']}"
            try:
                test = logrank({a["key"]: drawn[name][a["key"]], b["key"]: drawn[name][b["key"]]})
            except LogRankUndefined as exc:
                skipped.append({"test": f"finding:{pair}", "reason": str(exc)})
                continue
            found.append(
                {
                    "id": pair,
                    "dimension": name,
                    "months": HORIZON_MONTHS,
                    "groups": [a, b],
                    "diff_points": round((a["survival"] - b["survival"]) * 100, 2),
                    "logrank": {"statistic": round(test.statistic, 6), "df": test.df, "p": round_p(test.p_value)},
                }
            )
    found.sort(key=lambda f: (-f["diff_points"], f["id"]))
    order = config.get(cfg, "findings.order")
    if order:
        found.sort(key=lambda f: order.index(f["id"]) if f["id"] in order else len(order))
    return found[: config.get(cfg, "findings.max_count")]
