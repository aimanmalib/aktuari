"""Measure what the live-call floor has to cover once the key is back on Basic (ADR 0032).

Three numbers, printed as JSON (no key, no raw bodies):

1. `/v1/key/info` (0 credits), sent through the receipted client: this month's credits used and the reset date.
   Skipped with `--offline`.
2. Daily churn from the stored `map` bodies: for each pair of consecutive refresh days, the ids a Basic refresh would
   want info for (new, or status or `last_historical_data` changed — the rule in `aktuari.fetch.wanted_ids`).
   When that is above what `refresh.basic_daily_credit_budget` allows, every Basic refresh spends its whole budget.
3. `aktuari.proof.basic_refresh_need` from the config: refresh need, floor, credits left for the live call.

Usage: python3 tools/measure_floor.py [--data DIR] [--offline]   (DIR holds aktuari.sqlite and mentah/)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aktuari import cmc, config, fetch, proof  # noqa: E402
from aktuari.store import Store  # noqa: E402


def churn(store: Store, map_path: str) -> list[dict]:
    """Ids a Basic refresh would want, day by day, from the stored map bodies (HTTP 200 only)."""
    days: dict[str, dict[int, tuple]] = defaultdict(dict)
    pages: dict[str, int] = defaultdict(int)
    for receipt in store.receipts(map_path):
        if receipt.http_status != 200:
            continue
        try:
            body = json.loads(store.read_raw(receipt))
        except (FileNotFoundError, ValueError):
            continue
        pages[receipt.fetched_at[:10]] += 1
        status = receipt.params.get("listing_status")
        for row in body.get("data") or []:
            days[receipt.fetched_at[:10]][row["id"]] = (status, row.get("last_historical_data"))
    out = []
    ordered = sorted(days)
    for before, after in zip(ordered, ordered[1:], strict=False):
        prev, cur = days[before], days[after]
        new = sum(1 for i in cur if i not in prev)
        changed = sum(1 for i in cur if i in prev and prev[i] != cur[i])
        out.append(
            {
                "day": after,
                "ids": len(cur),
                "new": new,
                "changed": changed,
                "wanted": new + changed,
                "map_pages": pages[after],
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=ROOT / "data", help="folder with aktuari.sqlite and mentah/")
    parser.add_argument("--offline", action="store_true", help="skip the /v1/key/info call")
    args = parser.parse_args(argv)
    cfg = config.load()
    result: dict = {}
    with Store(args.data / "aktuari.sqlite", args.data / "mentah") as store:
        if not args.offline:
            key = os.environ.get(config.get(cfg, "api.key_env"), "").strip()
            if not key:
                print("measure_floor: no key in the environment; use --offline", file=sys.stderr)
                return 2
            response = cmc.Client(cfg, key, store=store).get(config.get(cfg, "proof.key_info_endpoint"), {})
            data = response.json().get("data") or {}
            plan, usage = data.get("plan") or {}, data.get("usage") or {}
            result["key_info"] = {
                "fetched_at": response.receipt.fetched_at,
                "credit_count": response.receipt.credit_count,
                "sha256": response.receipt.sha256,
                "credit_limit_monthly": plan.get("credit_limit_monthly"),
                "reset": plan.get("credit_limit_monthly_reset_timestamp"),
                "month_used": (usage.get("current_month") or {}).get("credits_used"),
            }
        days = churn(store, config.get(cfg, "api.map.path"))
    pages = days[-1]["map_pages"] if days else 0
    listings = config.get(cfg, "api.listings_latest.limit")
    spent = fetch.credit_estimate(cfg, map_calls=pages, info_ids=0, listings=listings)
    allowed = fetch.info_allowance(cfg, fetch.BASIC, spent, 10**9)
    result["churn"] = {
        "days": days,
        "min_wanted": min((d["wanted"] for d in days), default=None),
        "info_ids_a_basic_run_allows": allowed,
    }
    result["floor"] = proof.basic_refresh_need(cfg)
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
