"""Survivorship bias, measured (ADR 0042): the same life table counted twice.

A life table built only from the assets CoinMarketCap lists as `active` today leaves out every asset that has since
become inactive or untracked - most of which left the ranking. That is the version a reader gets from a list of
coins that exist today. Aktuari counts every asset that was ever in a monthly ranking. This module puts the two side
by side at one age (`survivorship.months`):

- survivors only: the life table's own rules (ADR 0031: entry, exit after `exit_after_missing` missing snapshots,
  first snapshot left out) applied to the assets whose listing status today is in `survivorship.statuses`;
- every asset: the same rules on every asset on the curve; this number must equal the life table's own (`all`).

Both come from the spells kept in the life-table document and the catalogue's status today; no API call, and no
second set of rules - the outcome and the Kaplan-Meier estimate are the life table's (`aktuari.lifetable`).
"""

from __future__ import annotations

from aktuari import config, lifetable
from aktuari.stats.km import kaplan_meier


def config_errors(cfg: dict) -> list[str]:
    """`survivorship.statuses` must be a non-empty list of status names and `months` a positive whole number."""
    block = cfg.get("survivorship", {})
    errors = []
    statuses = block.get("statuses")
    if not isinstance(statuses, list) or not statuses or not all(isinstance(s, str) and s for s in statuses):
        errors.append("survivorship.statuses must be a non-empty list of listing statuses")
    months = block.get("months")
    if not isinstance(months, int) or isinstance(months, bool) or months <= 0:
        errors.append("survivorship.months must be a positive whole number of months")
    return errors


def _estimate(spells: list[lifetable.Spell], last_index: int, months: int, cfg: dict) -> dict:
    """Assets, exits and the share still ranked at `months` (per 1,000, 95% interval); no share when fewer than
    `life_table.min_at_risk` assets are still at risk at that age."""
    outcomes = [lifetable.outcome(s, last_index, cfg) for s in spells]
    durations = [d for d, _ in outcomes]
    exited = [e for _, e in outcomes]
    row = {"n": len(spells), "exited": sum(exited), "at_risk": sum(1 for d in durations if d >= months)}
    if not spells or row["at_risk"] < config.get(cfg, "life_table.min_at_risk"):
        return {**row, "per": None, "lo": None, "hi": None}
    s, lo, hi = kaplan_meier(durations, exited, confidence=config.get(cfg, "definitions.confidence_level")).at(months)
    return {**row, "per": lifetable.per(s, cfg), "lo": lifetable.per(lo, cfg), "hi": lifetable.per(hi, cfg)}


def compute(document: dict, statuses_by_id: dict[int, str], cfg: dict) -> dict | None:
    """{months, statuses, survivors, every}, or None without asset spells in the life-table document.

    `statuses_by_id` = {asset id: listing status today} from the catalogue; an asset ranked once but missing from the
    catalogue has no status today and is counted only in `every`."""
    rows = document.get("assets") or []
    if not rows:
        return None
    last_index = len(document["dates"]) - 1
    first_cut = 0 if config.get(cfg, "life_table.exclude_first_snapshot") else -1
    used = [s for s in (lifetable.Spell(*row) for row in rows) if s.first > first_cut]
    keep = set(config.get(cfg, "survivorship.statuses"))
    survivors = [s for s in used if statuses_by_id.get(s.asset_id) in keep]
    months = config.get(cfg, "survivorship.months")
    return {
        "months": months,
        "statuses": sorted(keep),
        "survivors": _estimate(survivors, last_index, months, cfg),
        "every": _estimate(used, last_index, months, cfg),
    }


def matches_table(result: dict, document: dict) -> bool:
    """True when the every-asset share equals the life table's own share at the same age (the page prints both)."""
    for row in document.get("all", {}).get("horizons", []):
        if row["months"] == result["months"]:
            return row["per"] == result["every"]["per"]
    return True
