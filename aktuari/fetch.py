"""Fetch the catalogue from CoinMarketCap into the local store (PRD K5, K13). Every HTTP exchange is a receipt.

Order of a run: `/v1/key/info` (credits before), `map` for each listing status in pages of `api.map.page_size`,
`listings/latest`, `listings/historical` for each snapshot date not yet stored (see aktuari.history), `info` in
batches of `api.info.batch_size`, then `/v1/key/info` again (credits after).

Two modes (config `refresh.basic_from`, see aktuari.config.refresh_mode):
- event: info for every id in the map.
- basic: info only for ids that are new or whose status or last date changed since the stored snapshot, and only
  as many as the daily credit budget (`refresh.basic_daily_credit_budget`) leaves after map and listings. The rest
  wait for the next day; they are still missing info then, so they are picked first.

A dry run sends nothing: it plans the calls from the stored snapshot and estimates credits with the rules in
`api.credits` (labelled simulated).
"""

from __future__ import annotations

import logging
import math
import re
from dataclasses import dataclass, field
from datetime import date

from aktuari import config, history, receipts, snapshot
from aktuari.cmc import CMCError

log = logging.getLogger("aktuari.fetch")

EVENT = "event"
BASIC = "basic"


@dataclass
class Summary:
    mode: str
    dry_run: bool = False
    calls: int = 0
    credits: int = 0
    by_status: dict = field(default_factory=dict)
    info_wanted: int = 0
    info_requested: int = 0
    info_received: int = 0
    info_skipped: list = field(default_factory=list)
    info_deferred: int = 0
    credits_used_today: dict = field(default_factory=dict)
    history_fetched: list = field(default_factory=list)
    history_refused: list = field(default_factory=list)

    def lines(self) -> list[str]:
        label = "simulated" if self.dry_run else "measured"
        statuses = ", ".join(f"{name} {count}" for name, count in self.by_status.items())
        rows = [
            f"mode {self.mode} ({label})",
            f"calls {self.calls}, credits {self.credits}",
            f"map ids: {statuses}",
            f"info: wanted {self.info_wanted}, requested {self.info_requested}, received {self.info_received}, "
            f"skipped {len(self.info_skipped)}, deferred {self.info_deferred}",
            f"historical listings: fetched {len(self.history_fetched)}, refused {len(self.history_refused)}",
        ]
        if self.credits_used_today:
            rows.append(
                "key info credits used today: " + ", ".join(f"{k} {v}" for k, v in self.credits_used_today.items())
            )
        return rows


def credit_estimate(cfg: dict, *, map_calls: int, info_ids: int, listings: int, historical: int = 0) -> int:
    rule = config.get(cfg, "api.credits")
    size, per = config.get(cfg, "api.info.batch_size"), rule["info_ids_per_credit"]
    full, rest = divmod(info_ids, size)
    info_credits = full * math.ceil(size / per) + math.ceil(rest / per)
    return (
        map_calls * rule["map_per_call"]
        + info_credits
        + math.ceil(listings / rule["listings_per_credit"])
        + historical * history.credits_per_call(cfg)
        + 2 * rule["key_info_per_call"]
    )


def map_calls_for(count: int, page_size: int) -> int:
    """Pages read for `count` ids: a full last page needs one more (short) call to know it was the last."""
    return count // page_size + 1


def wanted_ids(mode: str, current: dict[int, dict], previous: snapshot.Snapshot | None) -> list[int]:
    """Ids to ask `info` for, newest id first. Event mode: all. Basic mode: missing info, or status/last changed."""
    if mode == EVENT or previous is None:
        return sorted(current, reverse=True)
    old = {a["id"]: a for a in previous.assets}
    chosen = []
    for asset_id, row in current.items():
        before = old.get(asset_id)
        seen = (row.get("status"), row.get("last_historical_data"))
        if asset_id not in previous.info_ids or before is None or (before["status"], before["last_seen"]) != seen:
            chosen.append(asset_id)
    return sorted(chosen, reverse=True)


def info_allowance(cfg: dict, mode: str, spent: int, count: int) -> int:
    """How many of `count` wanted ids fit: all in event mode; within the remaining daily budget in basic mode."""
    if mode == EVENT:
        return count
    left = (
        config.get(cfg, "refresh.basic_daily_credit_budget") - spent - config.get(cfg, "api.credits.key_info_per_call")
    )
    return max(0, min(count, left * config.get(cfg, "api.credits.info_ids_per_credit")))


def stored_dates(previous: snapshot.Snapshot | None) -> set[str]:
    return {h["date"] for h in previous.history} if previous else set()


class Fetcher:
    def __init__(self, client, cfg: dict, mode: str, today: date | None = None):
        self.client, self.cfg, self.mode = client, cfg, mode
        self.today = today or receipts.utc_now().date()
        self.summary = Summary(mode=mode)

    def _get(self, path: str, params: dict) -> dict:
        response = self.client.get(path, params)
        self.summary.calls += 1
        self.summary.credits += response.receipt.credit_count or 0
        return response.json()

    def key_info(self, moment: str) -> None:
        data = self._get(config.get(self.cfg, "proof.key_info_endpoint"), {}).get("data") or {}
        used = ((data.get("usage") or {}).get("current_day") or {}).get("credits_used")
        if used is not None:
            self.summary.credits_used_today[moment] = used

    def map_status(self, status: str) -> list[dict]:
        api = config.get(self.cfg, "api.map")
        rows, start = [], 1
        while True:
            params = {"listing_status": status, "start": start, "limit": api["page_size"], "aux": api["aux"]}
            page = self._get(api["path"], params).get("data") or []
            rows.extend(page)
            if len(page) < api["page_size"]:
                return rows
            start += api["page_size"]

    def listings(self) -> None:
        api = config.get(self.cfg, "api.listings_latest")
        self._get(api["path"], {"limit": api["limit"]})

    def historical(self, stored: set[str]) -> None:
        """One call per missing snapshot date. A 400 (a date the plan refuses) is kept as a receipt and skipped."""
        api = config.get(self.cfg, "api.listings_historical")
        for day in history.wanted(self.cfg, self.today, stored):
            try:
                self._get(api["path"], {"date": day, "limit": api["limit"]})
            except CMCError as exc:
                if exc.receipt is None or exc.receipt.http_status != 400:
                    raise
                self.summary.calls += 1
                self.summary.history_refused.append(day)
                continue
            self.summary.history_fetched.append(day)

    def info(self, ids: list[int]) -> None:
        size = config.get(self.cfg, "api.info.batch_size")
        for i in range(0, len(ids), size):
            self._info_batch(ids[i : i + size])

    def _info_batch(self, batch: list[int]) -> None:
        api = config.get(self.cfg, "api.info")
        self.summary.info_requested += len(batch)
        try:
            data = self._get(api["path"], {**api["params"], "id": ",".join(str(i) for i in batch)}).get("data") or {}
        except CMCError as exc:
            if exc.receipt is None or exc.receipt.http_status != 400:
                raise
            self.summary.calls += 1
            self.summary.info_requested -= len(batch)
            self._retry_without_invalid(batch, exc.receipt.error_message or "")
            return
        self.summary.info_received += len(data)

    def _retry_without_invalid(self, batch: list[int], message: str) -> None:
        """A 400 names the ids it rejects: drop those and ask again; otherwise split the batch in two."""
        named = {int(n) for n in re.findall(r"\d+", message)} & set(batch)
        if named:
            self.summary.info_skipped.extend(sorted(named))
            rest = [i for i in batch if i not in named]
            if rest:
                self._info_batch(rest)
        elif len(batch) == 1:
            self.summary.info_skipped.append(batch[0])
        else:
            half = len(batch) // 2
            self._info_batch(batch[:half])
            self._info_batch(batch[half:])

    def run_history(self, previous: snapshot.Snapshot | None) -> Summary:
        """Only the missing historical listings (a plan upgrade, a first fetch), between two key info calls."""
        self.key_info("before")
        self.historical(stored_dates(previous))
        self.key_info("after")
        return self.summary

    def run(self, previous: snapshot.Snapshot | None) -> Summary:
        self.key_info("before")
        current: dict[int, dict] = {}
        for status in config.get(self.cfg, "api.map.listing_statuses"):
            rows = self.map_status(status)
            self.summary.by_status[status] = len(rows)
            for row in rows:
                current.setdefault(row["id"], {**row, "status": status})
        self.listings()
        self.historical(stored_dates(previous))
        wanted = wanted_ids(self.mode, current, previous)
        allowed = info_allowance(self.cfg, self.mode, self.summary.credits, len(wanted))
        self.summary.info_wanted, self.summary.info_deferred = len(wanted), len(wanted) - allowed
        self.info(wanted[:allowed])
        self.key_info("after")
        return self.summary


def dry_run(cfg: dict, mode: str, previous: snapshot.Snapshot | None, today: date | None = None) -> Summary:
    """Plan a run from the stored snapshot without sending anything; credits are estimates (api.credits)."""
    summary = Summary(mode=mode, dry_run=True)
    if previous is None:
        return summary
    page_size = config.get(cfg, "api.map.page_size")
    current: dict[int, dict] = {}
    map_calls = 0
    for status in config.get(cfg, "api.map.listing_statuses"):
        rows = [a for a in previous.assets if a["status"] == status]
        summary.by_status[status] = len(rows)
        map_calls += map_calls_for(len(rows), page_size)
        for a in rows:
            current[a["id"]] = {"status": status, "last_historical_data": a.get("last_seen")}
    listings = config.get(cfg, "api.listings_latest.limit")
    summary.history_fetched = history.wanted(cfg, today or receipts.utc_now().date(), stored_dates(previous))
    historical = len(summary.history_fetched)
    spent = credit_estimate(cfg, map_calls=map_calls, info_ids=0, listings=listings, historical=historical)
    wanted = wanted_ids(mode, current, previous)
    allowed = info_allowance(cfg, mode, spent, len(wanted))
    summary.info_wanted, summary.info_requested, summary.info_deferred = len(wanted), allowed, len(wanted) - allowed
    batches = math.ceil(allowed / config.get(cfg, "api.info.batch_size"))
    summary.calls = 2 + map_calls + 1 + historical + batches
    summary.credits = credit_estimate(
        cfg, map_calls=map_calls, info_ids=allowed, listings=listings, historical=historical
    )
    return summary
