"""Read the latest fetched snapshot back out of the store: asset records for the model, today's status and rank.

For each listing status the latest complete `map` run is used (its first page and every page stored after it).
`info` is merged across all stored responses, newer answers winning, so a budgeted day that refreshes only some
ids still sees the rest. Birth is `definitions.birth_field` from the map, else `definitions.birth_fallback_field`
from info, and the field used is kept per asset (PRD K6). An id listed under two statuses keeps the first status in
`api.map.listing_statuses` order. Every receipt whose body was read is returned, so each number traces to one.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from aktuari import config
from aktuari.receipts import Receipt

PLATFORM_FIELDS = ("slug", "name")


@dataclass
class Snapshot:
    assets: list[dict]
    current: dict[int, dict]
    receipts: list[Receipt]
    snapshot_at: str
    info_ids: set[int] = field(default_factory=set)
    duplicates: int = 0


def _ok(receipts: list[Receipt]) -> list[Receipt]:
    return [r for r in receipts if r.http_status == 200]


def latest_map_run(receipts: list[Receipt], status: str) -> list[Receipt]:
    """Pages of the newest run for one status, in the order they were stored (receipts are oldest first)."""
    pages = [r for r in _ok(receipts) if r.params.get("listing_status") == status]
    starts = [i for i, r in enumerate(pages) if str(r.params.get("start", "1")) == "1"]
    return pages[starts[-1] :] if starts else []


def _platform(value) -> dict | None:
    if not isinstance(value, dict) or not value.get("slug"):
        return None
    return {name: value.get(name) for name in PLATFORM_FIELDS}


def _info_records(data) -> list[dict]:
    """`info` data is an object keyed by id; each value is a record (by id) or a list of records (by symbol)."""
    if isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    records = []
    for value in (data or {}).values():
        records.extend(value if isinstance(value, list) else [value])
    return [r for r in records if isinstance(r, dict) and "id" in r]


def _second(text: str) -> str:
    """'2026-11-22T15:04:05.123456Z' -> '2026-11-22T15:04:05Z'."""
    return text[:19] + "Z"


def read(store, cfg: dict) -> Snapshot | None:
    """The latest snapshot in `store`, or None when no map page has been stored yet."""
    api = config.get(cfg, "api")
    defs = config.get(cfg, "definitions")
    body = {}

    def payload(receipt: Receipt):
        body[receipt.sha256] = receipt
        return json.loads(store.read_raw(receipt).decode("utf-8")).get("data")

    map_receipts = store.receipts(api["map"]["path"])
    rows: dict[int, dict] = {}
    duplicates, first_page = 0, None
    for status in api["map"]["listing_statuses"]:
        for receipt in latest_map_run(map_receipts, status):
            first_page = first_page or receipt
            for row in payload(receipt) or []:
                if row["id"] in rows:
                    duplicates += 1
                    continue
                rows[row["id"]] = {**row, "status": status}
    if first_page is None:
        return None

    info: dict[int, dict] = {}
    for receipt in _ok(store.receipts(api["info"]["path"])):
        for record in _info_records(payload(receipt)):
            info[int(record["id"])] = record

    ranks: dict[int, int] = {}
    listings = _ok(store.receipts(api["listings_latest"]["path"]))
    if listings:
        for row in payload(listings[-1]) or []:
            ranks[row["id"]] = row.get("cmc_rank")

    assets, current = [], {}
    for asset_id in sorted(rows):
        row, extra = rows[asset_id], info.get(asset_id, {})
        birth, source = row.get(defs["birth_field"]), defs["birth_field"]
        if not birth:
            birth, source = extra.get(defs["birth_fallback_field"]), defs["birth_fallback_field"]
        last_seen = row.get(defs["death_time_field"])
        assets.append(
            {
                "id": asset_id,
                "symbol": row.get("symbol"),
                "name": row.get("name"),
                "status": row["status"],
                "birth": birth or None,
                "birth_source": source if birth else None,
                "last": last_seen if row["status"] == defs["death_status"] else None,
                "last_seen": last_seen,
                "tags": list(extra.get("tags") or []),
                "platform": _platform(row.get("platform")) or _platform(extra.get("platform")),
            }
        )
        current[asset_id] = {"status": row["status"], "rank": ranks.get(asset_id)}
    used = sorted(body.values(), key=lambda r: (r.fetched_at, r.sha256))
    return Snapshot(assets, current, used, _second(first_page.fetched_at), set(info), duplicates)
