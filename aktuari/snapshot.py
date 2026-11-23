"""Read the latest fetched snapshot back out of the store: asset records for the model, today's status and rank.

For each listing status the latest complete `map` run is used (see `latest_map_run`); a newer run that stopped half
way is passed over and its status named in `Snapshot.incomplete`, so `kira` can refuse a partial count.
`info` is merged across all stored responses, newer answers winning, so a budgeted day that refreshes only some
ids still sees the rest. `added` is `share.birth_field` (map, else info) for the inactive share (ADR 0004).
Birth is `definitions.birth_field` from the map, else `definitions.birth_fallback_field`
from info, and the field used is kept per asset (PRD K6). An id listed under two statuses keeps the first status in
`api.map.listing_statuses` order. Each stored historical listing (`listings/historical`, newest answer per date)
becomes a ranked list of ids for the fate table. Every receipt whose body was read is returned, so each number
traces to one.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from aktuari import config, history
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
    incomplete: list[str] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)


def _ok(receipts: list[Receipt]) -> list[Receipt]:
    return [r for r in receipts if r.http_status == 200]


def latest_map_run(receipts: list[Receipt], status: str, page_rows) -> tuple[list[Receipt], bool]:
    """(pages of the newest complete run for one status, whether a newer run was left out as incomplete).

    A run starts at a page with `start=1`. It is complete when its pages follow one another (each `start` is the
    previous one plus `limit`) and its last page holds fewer rows than `limit`, the way `ambil` stops. A run that
    stopped half way (a refused page, a killed process) is passed over for the newest complete one before it.
    `page_rows(receipt)` is the number of rows in a stored page. Receipts are oldest first."""
    pages = [r for r in _ok(receipts) if r.params.get("listing_status") == status]
    starts = [i for i, r in enumerate(pages) if str(r.params.get("start", "1")) == "1"]
    if not starts:
        return [], False
    bounds = list(zip(starts, starts[1:] + [len(pages)], strict=True))
    for position, (begin, end) in enumerate(reversed(bounds)):
        run = pages[begin:end]
        if _complete(run, page_rows):
            return run, position > 0
    return [], bool(bounds)


def _complete(run: list[Receipt], page_rows) -> bool:
    expected = 1
    for receipt in run:
        start, limit = int(receipt.params.get("start", 1)), int(receipt.params.get("limit", 0))
        if start != expected or limit < 1:
            return False
        expected += limit
    return page_rows(run[-1]) < limit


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
    """The latest snapshot in `store`, or None when no complete map run has been stored yet."""
    api = config.get(cfg, "api")
    defs = config.get(cfg, "definitions")
    share_field = config.get(cfg, "share.birth_field")
    body = {}

    def payload(receipt: Receipt):
        body[receipt.sha256] = receipt
        return json.loads(store.read_raw(receipt).decode("utf-8")).get("data")

    def rows_in(receipt: Receipt) -> int:
        return len(json.loads(store.read_raw(receipt).decode("utf-8")).get("data") or [])

    map_receipts = store.receipts(api["map"]["path"])
    rows: dict[int, dict] = {}
    duplicates, first_page, incomplete = 0, None, []
    for status in api["map"]["listing_statuses"]:
        run, passed_over = latest_map_run(map_receipts, status, rows_in)
        if passed_over:
            incomplete.append(status)
        for receipt in run:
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

    past = history.latest_by_date(store.receipts(api["listings_historical"]["path"]))
    ranked = [
        {"date": day, "ids": history.ranked_ids(payload(receipt)), "receipt": receipt.sha256}
        for day, receipt in sorted(past.items())
    ]

    assets, current = [], {}
    for asset_id in sorted(rows):
        row, extra = rows[asset_id], info.get(asset_id, {})
        birth, source = row.get(defs["birth_field"]), defs["birth_field"]
        if not birth:
            birth, source = extra.get(defs["birth_fallback_field"]), defs["birth_fallback_field"]
        last_seen = row.get(defs["death_time_field"])
        added = row.get(share_field) or extra.get(share_field)
        assets.append(
            {
                "id": asset_id,
                "symbol": row.get("symbol"),
                "name": row.get("name"),
                "status": row["status"],
                "birth": birth or None,
                "birth_source": source if birth else None,
                "added": added or None,
                "last": last_seen if row["status"] == defs["death_status"] else None,
                "last_seen": last_seen,
                "tags": list(extra.get("tags") or []),
                "platform": _platform(row.get("platform")) or _platform(extra.get("platform")),
            }
        )
        current[asset_id] = {"status": row["status"], "rank": ranks.get(asset_id)}
    used = sorted(body.values(), key=lambda r: (r.fetched_at, r.sha256))
    return Snapshot(assets, current, used, _second(first_page.fetched_at), set(info), duplicates, incomplete, ranked)
