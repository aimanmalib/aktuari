"""Historical top-N listings (PRD K5.3, K8): which dates to ask `listings/historical` for, and reading them back.

Dates are the `month_days` of every year from `first_year` to `last_year`, plus the first day of each of the last
`recent_months` months, all before today (config `api.listings_historical`). A plan that answers only recent
history (`plan_history_months`; the Basic plan answers 12 months) is not asked for older dates. A past ranking does
not change, so a date with a stored HTTP 200 answer is never fetched again; one call per date, so a newly allowed
date (a plan upgrade) is fetched on the next run.
"""

from __future__ import annotations

import math
from datetime import date

from aktuari import config
from aktuari.receipts import Receipt


def months_before(day: date, months: int) -> date:
    """The same day of the month `months` months earlier, clamped to the end of a shorter month."""
    year, month = divmod(day.year * 12 + day.month - 1 - months, 12)
    month += 1
    for last in (31, 30, 29, 28):
        try:
            return date(year, month, min(day.day, last))
        except ValueError:
            continue
    raise ValueError(f"no such month: {year}-{month}")


def snapshot_dates(cfg: dict, today: date) -> list[str]:
    """Every snapshot date the config asks for, oldest first, strictly before `today` (ISO dates)."""
    api = config.get(cfg, "api.listings_historical")
    days = {f"{year:04d}-{md}" for year in range(api["first_year"], api["last_year"] + 1) for md in api["month_days"]}
    first = today.replace(day=1)
    days.update(months_before(first, back).isoformat() for back in range(api["recent_months"]))
    return sorted(d for d in days if d < today.isoformat())


def within_plan(cfg: dict, day: str, today: date) -> bool:
    months = config.get(cfg, "api.listings_historical.plan_history_months")
    return months is None or day > months_before(today, months).isoformat()


def wanted(cfg: dict, today: date, stored: set[str]) -> list[str]:
    """Dates to fetch on this run: asked for by the config, allowed by the plan, not yet stored."""
    return [d for d in snapshot_dates(cfg, today) if d not in stored and within_plan(cfg, d, today)]


def credits_per_call(cfg: dict) -> int:
    limit = config.get(cfg, "api.listings_historical.limit")
    return math.ceil(limit / config.get(cfg, "api.credits.historical_per_credit"))


def latest_by_date(receipts: list[Receipt]) -> dict[str, Receipt]:
    """The newest HTTP 200 receipt for each `date` parameter. Receipts are oldest first."""
    found: dict[str, Receipt] = {}
    for receipt in receipts:
        day = receipt.params.get("date")
        if receipt.http_status == 200 and day:
            found[str(day)] = receipt
    return found


def ranked_ids(rows) -> list[int]:
    """Asset ids of one historical listing in rank order (`cmc_rank`; rows without a rank last, then by id)."""
    usable = [r for r in rows or [] if isinstance(r, dict) and isinstance(r.get("id"), int)]
    usable.sort(key=lambda r: (r.get("cmc_rank") if isinstance(r.get("cmc_rank"), int) else math.inf, r["id"]))
    return [r["id"] for r in usable]
