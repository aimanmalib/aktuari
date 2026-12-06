"""Monthly rankings since 2013 (ADR 0028): `listings/historical` at full depth on the first day of every month.

Config `api.rankings`: dates are the first day of each month from `first_date` to `last_date`; each date is asked
for in pages of `limit` rows (`start` = 1, 1 + limit, ...) while `paginate` is true and a page may not be the last,
at most `max_pages_per_date` pages. A page is the last only when it is empty, or short AND its highest `cmc_rank` is
below the last rank it was asked for (`start + limit - 1`): CMC sometimes answers a page a row or two short while
more ranks follow, so a short page alone does not end a date. These calls go to their own store
(`paths.rankings_database`, `paths.rankings_raw_dir`), so the top-100 fate table (`api.listings_historical`,
aktuari.history) never reads them.

A run is resumable: a (date, start) page with a stored HTTP 200 answer is never fetched again, and a date is done
when its last stored page is the last (see `next_start`). Calls go one at a time (the client paces them). Before
each call the run checks that the credits already reported by stored receipts (`credit_count`), plus the most this
call can cost (`limit` / `api.credits.historical_per_credit`), stay within `credit_cap`; otherwise it stops without
sending. A 400 (a date the plan refuses) is kept as a receipt and the date is skipped. `/v1/key/info` is called
before and after, and `info_check` (one `info` call by symbol) is sent once if no answer for it is stored.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import date
from typing import NamedTuple

from aktuari import config
from aktuari.cmc import CMCError


@dataclass
class Summary:
    dry_run: bool = False
    dates: int = 0
    dates_done: int = 0
    pages_fetched: list = field(default_factory=list)
    refused: list = field(default_factory=list)
    credits_before: int = 0
    credits_run: int = 0
    stopped_at_cap: tuple | None = None
    info_check: str = "stored"
    key_info: dict = field(default_factory=dict)

    def lines(self) -> list[str]:
        label = "simulated" if self.dry_run else "measured"
        rows = [
            f"rankings ({label}): dates done {self.dates_done}/{self.dates}, pages fetched {len(self.pages_fetched)}, "
            f"refused {len(self.refused)}",
            f"credits from stored receipts before this run {self.credits_before}, this run {self.credits_run}",
            f"info check: {self.info_check}",
        ]
        if self.stopped_at_cap:
            rows.append(f"stopped before {self.stopped_at_cap[0]} start {self.stopped_at_cap[1]}: credit cap reached")
        for moment, usage in self.key_info.items():
            rows.append(f"key info {moment}: " + ", ".join(f"{k} {v}" for k, v in usage.items()))
        return rows


def month_dates(cfg: dict) -> list[str]:
    """First day of every month from `first_date` to `last_date`, both included (ISO dates, oldest first)."""
    api = config.get(cfg, "api.rankings")
    first, last = date.fromisoformat(api["first_date"]), date.fromisoformat(api["last_date"])
    index, end = first.year * 12 + first.month - 1, last.year * 12 + last.month - 1
    return [date(i // 12, i % 12 + 1, 1).isoformat() for i in range(index, end + 1)]


def credits_per_call(cfg: dict) -> int:
    return math.ceil(config.get(cfg, "api.rankings.limit") / config.get(cfg, "api.credits.historical_per_credit"))


class Page(NamedTuple):
    rows: int
    top_rank: int  # highest cmc_rank on the page (0 when empty or unranked)


def page_of(data) -> Page:
    """Rows and highest `cmc_rank` of one answer's `data`."""
    if not isinstance(data, list):
        return Page(0, 0)
    ranks = [r.get("cmc_rank") for r in data if isinstance(r, dict) and isinstance(r.get("cmc_rank"), int)]
    return Page(len(data), max(ranks, default=0))


def _page(store, receipt) -> Page:
    return page_of(json.loads(store.read_raw(receipt).decode("utf-8")).get("data"))


def stored_pages(store, cfg: dict) -> tuple[dict[tuple[str, int], Page], set[str], int]:
    """({(date, start): Page} of stored HTTP 200 pages at this limit, dates refused with a 400, credits reported by
    every stored rankings receipt)."""
    api = config.get(cfg, "api.rankings")
    pages: dict[tuple[str, int], int] = {}
    refused: set[str] = set()
    spent = 0
    for receipt in store.receipts(api["path"]):
        spent += receipt.credit_count or 0
        params = receipt.params
        if str(params.get("limit")) != str(api["limit"]) or "date" not in params:
            continue
        if receipt.http_status == 200 and not receipt.error_code:
            pages[(str(params["date"]), int(params.get("start", 1)))] = _page(store, receipt)
        elif receipt.http_status == 400:
            refused.add(str(params["date"]))
    for receipt in store.receipts(config.get(cfg, "api.rankings.info_check.path")):
        spent += receipt.credit_count or 0
    return pages, refused, spent


def is_last(page: Page, start: int, limit: int) -> bool:
    """True when no page follows: it is empty, or short with its highest rank below `start + limit - 1`."""
    return page.rows == 0 or (page.rows < limit and page.top_rank < start + limit - 1)


def next_start(cfg: dict, day: str, pages: dict[tuple[str, int], Page]) -> int | None:
    """The `start` of the next page to fetch for `day`, or None when the date is done."""
    api = config.get(cfg, "api.rankings")
    start = 1
    for _ in range(api["max_pages_per_date"] if api["paginate"] else 1):
        page = pages.get((day, start))
        if page is None:
            return start
        if is_last(page, start, api["limit"]):
            return None
        start += api["limit"]
    return None


class Ranker:
    """Fetch the monthly rankings into `client.store` (the rankings store)."""

    def __init__(self, client, cfg: dict):
        self.client, self.cfg = client, cfg
        self.store = client.store
        self.summary = Summary()

    def _key_info(self, moment: str) -> None:
        response = self.client.get(config.get(self.cfg, "proof.key_info_endpoint"), {})
        usage = (response.json().get("data") or {}).get("usage") or {}
        found = {}
        for span in ("current_day", "current_month"):
            used = (usage.get(span) or {}).get("credits_used")
            if used is not None:
                found[f"{span} credits_used"] = used
        self.summary.key_info[moment] = found

    def _info_check(self, spent: int) -> int:
        check = config.get(self.cfg, "api.rankings.info_check")
        if self.store.latest_answer(check["path"], check["params"]) is not None:
            return spent
        if spent + check["max_credits"] > config.get(self.cfg, "api.rankings.credit_cap"):
            self.summary.info_check = "not sent: credit cap"
            return spent
        receipt = self.client.get(check["path"], check["params"]).receipt
        self.summary.info_check = f"sent, sha256 {receipt.sha256[:12]}"
        self.summary.credits_run += receipt.credit_count or 0
        return spent + (receipt.credit_count or 0)

    def run(self) -> Summary:
        api = config.get(self.cfg, "api.rankings")
        cap, cost = api["credit_cap"], credits_per_call(self.cfg)
        pages, refused, spent = stored_pages(self.store, self.cfg)
        self.summary.credits_before = spent
        days = month_dates(self.cfg)
        self.summary.dates = len(days)
        self._key_info("before")
        try:
            for day in days:
                if day in refused:
                    continue
                start = next_start(self.cfg, day, pages)
                while start is not None:
                    if spent + cost > cap:
                        self.summary.stopped_at_cap = (day, start)
                        return self._finish(spent, pages)
                    try:
                        response = self.client.get(api["path"], {"date": day, "limit": api["limit"], "start": start})
                    except CMCError as exc:
                        if exc.receipt is None or exc.receipt.http_status != 400:
                            raise
                        self.summary.refused.append(day)
                        refused.add(day)
                        break
                    used = response.receipt.credit_count or 0
                    spent += used
                    self.summary.credits_run += used
                    data = response.json().get("data")
                    pages[(day, start)] = page_of(data)
                    self.summary.pages_fetched.append((day, start, pages[(day, start)].rows))
                    start = next_start(self.cfg, day, pages)
            spent = self._info_check(spent)
            return self._finish(spent, pages)
        finally:
            self._key_info("after")

    def _finish(self, spent: int, pages: dict) -> Summary:
        self.summary.dates_done = sum(1 for d in month_dates(self.cfg) if next_start(self.cfg, d, pages) is None)
        return self.summary


def probe(client, cfg: dict) -> int:
    """The one-off depth check: rows answered for `probe_date` at `start` = limit + 1 (0 = one page holds a date).
    Its receipt goes to the rankings store like any other page, so a later run does not ask for it again."""
    api = config.get(cfg, "api.rankings")
    params = {"date": api["probe_date"], "limit": api["limit"], "start": api["limit"] + 1}
    data = client.get(api["path"], params).json().get("data")
    return len(data) if isinstance(data, list) else 0


def dry_run(store, cfg: dict) -> Summary:
    """What a run would ask for next, from the stored pages, without sending anything. A date with no stored page
    counts as one page; how many more pages it takes is only known from the answers."""
    pages, refused, spent = stored_pages(store, cfg)
    summary = Summary(dry_run=True, credits_before=spent)
    days = month_dates(cfg)
    summary.dates = len(days)
    for day in days:
        start = None if day in refused else next_start(cfg, day, pages)
        if start is None:
            summary.dates_done += 1
        else:
            summary.pages_fetched.append((day, start, None))
    summary.credits_run = len(summary.pages_fetched) * credits_per_call(cfg)
    check = config.get(cfg, "api.rankings.info_check")
    if store.latest_answer(check["path"], check["params"]) is None:
        summary.info_check = "would be sent"
        summary.credits_run += check["max_credits"]
    return summary
