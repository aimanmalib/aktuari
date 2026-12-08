"""The findings rule (PRD K9, restated for the inactive share by ADR 0016): which group comparisons the site may
present as findings.

Chosen after the computation, never before. Two groups of the same dimension qualify when each has at least
`findings.min_n_per_group` assets, their 95% intervals for the share inactive on CoinMarketCap do not overlap (when
`findings.require_non_overlapping_ci`), and the shares differ by at least `findings.min_diff_points` percentage points.
Qualifying pairs are taken largest gap first; a group already in `findings.max_per_group` findings is not used again,
so the list does not repeat one group against every other. At most `findings.max_count` are kept. A group named in
`findings.exclude_groups` ("dimension:key") is never one side of a finding (ADR 0037: assets with no listed tag are
mostly untracked, so a pair with that group measures tracking, not the tag). The statement of a finding is numbers and
definitions only.

The test is the two-proportion z-test with a pooled share, reported as its chi-squared form (z², one degree of
freedom). It compares two shares at one date; it says nothing about why they differ.
"""

from __future__ import annotations

import math
from collections import Counter
from itertools import combinations

from aktuari import config
from aktuari.groups import round_p
from aktuari.stats.logrank import chi2_sf

SIDE_FIELDS = ("key", "label", "n", "inactive", "share", "lower", "upper")


class TestUndefined(ValueError):
    """The two-proportion test has no value: both groups are all inactive or all active."""


def two_proportion(a: dict, b: dict) -> dict:
    """Pooled two-proportion z-test of `a` and `b` (rows with `n` and `inactive`), as chi-squared with one df."""
    n = a["n"] + b["n"]
    pooled = (a["inactive"] + b["inactive"]) / n
    variance = pooled * (1 - pooled) * (1 / a["n"] + 1 / b["n"])
    if variance <= 0:
        raise TestUndefined("both groups have the same share of 0 or 1")
    z = (a["inactive"] / a["n"] - b["inactive"] / b["n"]) / math.sqrt(variance)
    statistic = z * z
    return {"method": "two-proportion", "statistic": round(statistic, 6), "df": 1, "p": round_p(chi2_sf(statistic, 1))}


def gap_points(a: dict, b: dict, count: str = "inactive") -> float:
    """`a`'s share minus `b`'s in percentage points, 2 decimals, from the counts (`count` of `n`), not from the shares
    the model rounds to 6 decimals: rounding twice can move the last digit (167 of 1,189 against 20 of 505 is 10.085
    points, 10.09; from the rounded shares it is 10.08)."""
    return round((a[count] / a["n"] - b[count] / b["n"]) * 100, 2)


def excluded(cfg: dict) -> set[tuple[str, str]]:
    """The (dimension, key) groups that are never one side of a finding (`findings.exclude_groups`)."""
    return {tuple(item.split(":", 1)) for item in config.get(cfg, "findings.exclude_groups")}


def qualifies(a: dict, b: dict, cfg: dict) -> bool:
    """`a` and `b` are share rows (see aktuari.share) with a share computed."""
    rule = config.get(cfg, "findings")
    if a["share"] is None or b["share"] is None:
        return False
    if min(a["n"], b["n"]) < rule["min_n_per_group"]:
        return False
    if abs(a["share"] - b["share"]) * 100 < rule["min_diff_points"]:
        return False
    apart = a["upper"] < b["lower"] or b["upper"] < a["lower"]
    return apart or not rule["require_non_overlapping_ci"]


def candidates(groups: dict[str, list[dict]], cfg: dict, skipped: list[dict]) -> list[dict]:
    """Every qualifying pair with its test, largest gap first. A pair whose test has no value is named in `skipped`."""
    found, left_out = [], excluded(cfg)
    for name, rows in groups.items():
        rows = [r for r in rows if (name, r["key"]) not in left_out]
        for first, second in combinations(rows, 2):
            if not qualifies(first, second, cfg):
                continue
            a, b = (first, second) if first["share"] >= second["share"] else (second, first)
            pair = f"{name}-{a['key']}-vs-{b['key']}"
            try:
                test = two_proportion(a, b)
            except TestUndefined as exc:
                skipped.append({"test": f"finding:{pair}", "reason": str(exc)})
                continue
            found.append(
                {
                    "id": pair,
                    "dimension": name,
                    "groups": [{k: a[k] for k in SIDE_FIELDS}, {k: b[k] for k in SIDE_FIELDS}],
                    "diff_points": gap_points(a, b),
                    "test": test,
                }
            )
    found.sort(key=lambda f: (-f["diff_points"], f["id"]))
    return found


def select(groups: dict[str, list[dict]], cfg: dict, skipped: list[dict] | None = None) -> list[dict]:
    """The findings: `groups` is the share section's groups by dimension (`model["share"]["groups"]`)."""
    skipped = [] if skipped is None else skipped
    limit = config.get(cfg, "findings.max_per_group")
    used: Counter = Counter()
    chosen = []
    for found in candidates(groups, cfg, skipped):
        keys = [(found["dimension"], side["key"]) for side in found["groups"]]
        if any(used[k] >= limit for k in keys):
            continue
        used.update(keys)
        chosen.append(found)
    order = config.get(cfg, "findings.order")
    if order:
        chosen.sort(key=lambda f: order.index(f["id"]) if f["id"] in order else len(order))
    return chosen[: config.get(cfg, "findings.max_count")]
