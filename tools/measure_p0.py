"""Measure what the API key can do before the full fetch (PRD §9 P0, gate G0).

Calls, all with the key from the environment (`api.key_env`), each one a receipt in a separate store under `data/`:
1. `/v1/key/info`: plan name and credits.
2. `map` for each listing status with `api.map.aux`, every page: count per status, and how many rows carry each
   date field (`first_historical_data`, `last_historical_data`).
3. `info` for a sample of ids per status (evenly spread over the id order, `api.info.batch_size` per status):
   how many have tags, `date_added`, `date_launched`.
4. `listings/historical?date=2014-01-01&limit=5`: can this plan read history at all?
5. `/v1/key/info` again: credits used by this run.

Prints one JSON document (also written to `--out`). `--receipts FILE` also writes this run's receipts (endpoint,
parameters without the key, time, status, credits, SHA-256 of the body; no local paths) for citing in FEEDBACK.md.
Nothing here prints the key.

    python tools/measure_p0.py [--out data/p0.json] [--receipts docs/receipts/p0.json]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aktuari import cmc, config  # noqa: E402
from aktuari.store import Store  # noqa: E402

KEY_INFO = "/v1/key/info"
HISTORICAL = "/v1/cryptocurrency/listings/historical"
DATE_FIELDS = ("first_historical_data", "last_historical_data")
INFO_FIELDS = ("tags", "date_added", "date_launched")


def key_info(client) -> dict:
    data = client.get(KEY_INFO).json()["data"]
    plan, usage = data.get("plan", {}), data.get("usage", {})
    return {
        "credit_limit_monthly": plan.get("credit_limit_monthly"),
        "rate_limit_minute": plan.get("rate_limit_minute"),
        "used_today": usage.get("current_day", {}).get("credits_used"),
        "used_month": usage.get("current_month", {}).get("credits_used"),
        "left_month": usage.get("current_month", {}).get("credits_left"),
    }


def map_status(client, cfg: dict, status: str) -> list[dict]:
    m = config.get(cfg, "api.map")
    rows, start = [], 1
    while True:
        params = {"listing_status": status, "aux": m["aux"], "start": start, "limit": m["page_size"]}
        page = client.get(m["path"], params).json()["data"]
        rows += page
        if len(page) < m["page_size"]:
            return rows
        start += m["page_size"]


def spread(ids: list[int], n: int) -> list[int]:
    """`n` ids evenly spaced over the sorted list (all of them when there are fewer)."""
    ids = sorted(ids)
    if len(ids) <= n:
        return ids
    return [ids[i * len(ids) // n] for i in range(n)]


def info_sample(client, cfg: dict, ids: list[int]) -> dict:
    if not ids:
        return {"asked": 0, "returned": 0} | {f"with_{f}": 0 for f in INFO_FIELDS}
    info = config.get(cfg, "api.info")
    params = dict(info["params"]) | {"id": ",".join(map(str, ids))}
    data = client.get(info["path"], params).json()["data"]
    rows = list(data.values())
    return {"asked": len(ids), "returned": len(rows)} | {
        f"with_{f}": sum(1 for r in rows if r.get(f)) for f in INFO_FIELDS
    }


def historical(client) -> dict:
    try:
        data = client.get(HISTORICAL, {"date": "2014-01-01", "limit": 5}).json()["data"]
        return {"readable": True, "rows": len(data)}
    except cmc.CMCError as exc:
        r = exc.receipt
        return {
            "readable": False,
            "http_status": r.http_status if r else None,
            "error_code": r.error_code if r else None,
        }


def measure(client, cfg: dict) -> dict:
    earlier = len(client.store.receipts())
    before = key_info(client)
    statuses, samples = {}, {}
    size = int(config.get(cfg, "api.info.batch_size"))
    for status in config.get(cfg, "api.map.listing_statuses"):
        rows = map_status(client, cfg, status)
        statuses[status] = {"count": len(rows)} | {f"with_{f}": sum(1 for r in rows if r.get(f)) for f in DATE_FIELDS}
        samples[status] = info_sample(client, cfg, spread([r["id"] for r in rows], size))
    history = historical(client)
    after = key_info(client)
    return {
        "key_info_before": before,
        "map": statuses,
        "info_sample": samples,
        "listings_historical_2014": history,
        "key_info_after": after,
        "calls": client.calls_sent,
        "credits_used": sum(r.credit_count or 0 for r in client.store.receipts()[earlier:]),
    }


def public_receipts(receipts) -> list[dict]:
    """Receipts as committed: everything but the local raw-file path."""
    return [{k: v for k, v in r.to_dict().items() if k != "raw_path"} for r in receipts]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="data/p0.json")
    parser.add_argument("--receipts", help="also write this run's receipts here")
    args = parser.parse_args(argv)
    cfg = config.load()
    key_env = config.get(cfg, "api.key_env")
    if not os.environ.get(key_env, "").strip():
        print(f"no key: set {key_env} in the environment", file=sys.stderr)
        return 2
    data = ROOT / "data"
    with Store(data / "p0.sqlite", data / "p0-mentah") as store:
        client = cmc.Client.from_env(cfg, store=store)
        earlier = len(store.receipts())
        result = measure(client, cfg)
        if args.receipts:
            text = json.dumps(public_receipts(store.receipts()[earlier:]), indent=1)
            (ROOT / args.receipts).write_text(text + "\n", encoding="utf-8")
    text = json.dumps(result, indent=2)
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
