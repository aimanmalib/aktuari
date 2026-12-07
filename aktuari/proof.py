"""Live proof for one asset: ask CoinMarketCap `/v2/cryptocurrency/info?id=` with the server's key (PRD K11, S5).

Every answer is a JSON document with the request (as a `curl` line that names `$CMC_API_KEY`, never the value), the
receipt of the call (time, HTTP status, `credit_count`, SHA-256 of the body) and an excerpt of the fields the asset page
uses. Answers are cached per id for `proof.cache_seconds`. A cache miss costs a call only within the limits:
`proof.per_ip_per_minute` per visitor, `proof.global_per_minute` overall, and none while the month's remaining credits
(from `proof.key_info_endpoint`, checked every `proof.key_info_seconds`) are below
`proof.shutdown_below_monthly_credits`. When a limit or an error stops a call, the last answer for that id is returned
labelled "cached" with the reason. The last answer is the one in memory or, after a restart, the newest successful
receipt for that id in the proof store; with neither, the reply is an error document with the same reason.
With no key, ids in an offline recording (`aktuari layan --recorded`, see `aktuari.recorded`) answer from it instead.
"""

from __future__ import annotations

import copy
import shlex
import threading
import time
import urllib.parse
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from aktuari import cmc, recorded
from aktuari import config as cfgmod

LIVE, CACHED = "live", "cached"
FRESH, RATE_IP, RATE_GLOBAL, CREDIT_FLOOR, NO_KEY, CMC_ERROR, UNKNOWN_ID = (
    "fresh_cache",
    "rate_limit_ip",
    "rate_limit_global",
    "credit_floor",
    "no_key",
    "cmc_error",
    "unknown_id",
)
REASONS = (FRESH, RATE_IP, RATE_GLOBAL, CREDIT_FLOOR, NO_KEY, CMC_ERROR, UNKNOWN_ID)
WINDOW_SECONDS = 60.0
# HTTP status for an error document when nothing is cached for the id.
STATUS_FOR = {RATE_IP: 429, RATE_GLOBAL: 429, CREDIT_FLOOR: 503, NO_KEY: 503, CMC_ERROR: 502, UNKNOWN_ID: 404}
# The only parameter we send is the id, so HTTP 400 from CoinMarketCap means it does not know the id (ADR 0030).
UNKNOWN_ID_HTTP = 400


@dataclass(frozen=True)
class Entry:
    at: float
    document: dict


class Window:
    """Sliding one-minute counter."""

    def __init__(self, limit: int):
        self.limit = limit
        self.times: deque[float] = deque()

    def prune(self, now: float) -> None:
        while self.times and now - self.times[0] >= WINDOW_SECONDS:
            self.times.popleft()

    def full(self, now: float) -> bool:
        self.prune(now)
        return len(self.times) >= self.limit

    def retry_after(self, now: float) -> int:
        return max(1, int(WINDOW_SECONDS - (now - self.times[0])) + 1) if self.times else 1


class Proof:
    def __init__(
        self,
        cfg: dict,
        key: str | None,
        *,
        store_factory: Callable[[], object] | None = None,
        clock: Callable[[], float] = time.monotonic,
        wall: Callable[[], float] = time.time,
        client_kwargs: dict | None = None,
        recordings: dict[str, dict] | None = None,
    ):
        proof = cfgmod.get(cfg, "proof")
        self._cfg = copy.deepcopy(cfg)
        self._cfg["api"]["retry"]["max_attempts"] = proof["max_attempts"]
        self._key = key or None
        self._endpoint = proof["endpoint"]
        self._key_info = proof["key_info_endpoint"]
        self._ttl = float(proof["cache_seconds"])
        self._key_info_ttl = float(proof["key_info_seconds"])
        self._floor = int(proof["shutdown_below_monthly_credits"])
        self._fields = list(proof["excerpt_fields"])
        self._max_entries = int(proof["cache_max_entries"])
        self._per_ip_limit = int(proof["per_ip_per_minute"])
        self._global = Window(int(proof["global_per_minute"]))
        self._per_ip: dict[str, Window] = {}
        self._base_url = cfgmod.get(cfg, "api.base_url").rstrip("/")
        self._header = cfgmod.get(cfg, "api.key_header")
        self._key_env = cfgmod.get(cfg, "api.key_env")
        self._store_factory = store_factory or (lambda: None)
        self._clock = clock
        self._wall = wall  # epoch seconds, to age answers read back from stored receipts
        self._client_kwargs = dict(client_kwargs or {})
        self._cache: dict[str, Entry] = {}
        self._recordings = dict(recordings or {})  # offline demo only (aktuari.recorded)
        self._lock = threading.Lock()
        self._call_lock = threading.Lock()
        self._credits_left: int | None = None
        self._credits_checked: float | None = None

    def curl(self, asset_id: str) -> str:
        url = f"{self._base_url}{self._endpoint}?{urllib.parse.urlencode({'id': asset_id})}"
        return f'curl -sS -H "{self._header}: ${self._key_env}" {shlex.quote(url)}'

    def lookup(self, asset_id: str, bucket: str) -> tuple[int, dict]:
        """(HTTP status for our reply, JSON document) for one asset id (digits only, checked by the caller)."""
        now = self._clock()
        with self._lock:
            entry = self._cache.get(asset_id)
            if entry and now - entry.at < self._ttl:
                return 200, self._cached(entry, now, FRESH)
            reason = self._blocked(bucket, now)
            if reason is None:
                self._global.times.append(now)
                self._per_ip.setdefault(bucket, Window(self._per_ip_limit)).times.append(now)
            else:
                retry = self._retry_after(reason, self._per_ip.get(bucket), now)
        if reason is not None:
            return self._refused(asset_id, entry, now, reason, retry_after=retry)
        with self._call_lock:
            if self._below_floor(now):
                return self._refused(asset_id, entry, now, CREDIT_FLOOR)
            try:
                response = self._call(self._endpoint, {"id": asset_id})
            except cmc.CMCError as exc:
                unknown = exc.receipt is not None and exc.receipt.http_status == UNKNOWN_ID_HTTP
                return self._refused(asset_id, entry, now, UNKNOWN_ID if unknown else CMC_ERROR, exc.receipt)
        document = self._document(asset_id, response)
        with self._lock:
            self._remember(asset_id, Entry(now, document))
        return 200, {**document, "source": LIVE, "reason": None, "age_seconds": 0}

    def _blocked(self, bucket: str, now: float) -> str | None:
        if not self._key:
            return NO_KEY
        if self._credits_left is not None and self._credits_left < self._floor:
            return CREDIT_FLOOR
        for name, window in list(self._per_ip.items()):
            window.prune(now)
            if not window.times:
                del self._per_ip[name]
        if bucket in self._per_ip and self._per_ip[bucket].full(now):
            return RATE_IP
        if self._global.full(now):
            return RATE_GLOBAL
        return None

    def _retry_after(self, reason: str, bucket_window: Window | None, now: float) -> int | None:
        if reason == RATE_IP and bucket_window is not None:
            return bucket_window.retry_after(now)
        if reason == RATE_GLOBAL:
            return self._global.retry_after(now)
        return None

    def _refused(
        self, asset_id: str, entry: Entry | None, now: float, reason: str, receipt=None, retry_after: int | None = None
    ) -> tuple[int, dict]:
        if entry is None and reason != NO_KEY:
            entry = self._stored(asset_id)
        if entry is not None:
            return 200, self._cached(entry, now, reason)
        if reason == NO_KEY and asset_id in self._recordings:
            return 200, recorded.answer(self._recordings[asset_id])
        document = {"id": asset_id, "source": None, "reason": reason, "request": {"curl": self.curl(asset_id)}}
        if receipt is not None:
            document["receipt"] = _receipt_fields(receipt)
        if retry_after is not None:
            document["retry_after_seconds"] = retry_after
        return STATUS_FOR[reason], document

    def _cached(self, entry: Entry, now: float, reason: str) -> dict:
        return {**entry.document, "source": CACHED, "reason": reason, "age_seconds": max(0, int(now - entry.at))}

    def _stored(self, asset_id: str) -> Entry | None:
        """The last answer for this id from the receipt store: after a restart a refusal is still a labelled answer."""
        store = self._store_factory()
        if store is None:
            return None
        try:
            receipt = store.latest_answer(self._endpoint, {"id": asset_id})
            if receipt is None:
                return None
            response = cmc.Response(receipt, store.read_raw(receipt))
            fetched = datetime.fromisoformat(receipt.fetched_at.replace("Z", "+00:00")).timestamp()
        except (OSError, ValueError):
            return None  # a missing or altered body is not shown as a CoinMarketCap answer
        finally:
            store.close()
        entry = Entry(self._clock() - max(0.0, self._wall() - fetched), self._document(asset_id, response))
        if entry.document["excerpt"] is None:
            return None
        with self._lock:
            if asset_id not in self._cache:
                self._remember(asset_id, entry)
        return entry

    def _remember(self, asset_id: str, entry: Entry) -> None:
        self._cache[asset_id] = entry
        while len(self._cache) > self._max_entries:
            oldest = min(self._cache, key=lambda name: self._cache[name].at)
            del self._cache[oldest]

    def _call(self, path: str, params: dict) -> cmc.Response:
        store = self._store_factory()
        try:
            client = cmc.Client(self._cfg, self._key, store=store, **self._client_kwargs)
            return client.get(path, params)
        finally:
            if store is not None:
                store.close()

    def _below_floor(self, now: float) -> bool:
        """Refresh the month's remaining credits when the last check is older than `proof.key_info_seconds`."""
        if self._credits_checked is None or now - self._credits_checked >= self._key_info_ttl:
            self._credits_checked = now
            try:
                usage = self._call(self._key_info, {}).json().get("data", {}).get("usage", {})
                left = usage.get("current_month", {}).get("credits_left")
                if isinstance(left, int) and not isinstance(left, bool):
                    self._credits_left = left
            except (cmc.CMCError, ValueError, AttributeError):
                pass  # unknown stays unknown; the per-minute limits still bound spending
        return self._credits_left is not None and self._credits_left < self._floor

    def _document(self, asset_id: str, response: cmc.Response) -> dict:
        try:
            data = response.json().get("data")
        except (ValueError, AttributeError):
            data = None
        record = data.get(asset_id) if isinstance(data, dict) else None
        if isinstance(record, list):
            record = record[0] if record else None
        excerpt = {name: record.get(name) for name in self._fields} if isinstance(record, dict) else None
        return {
            "id": asset_id,
            "request": {
                "method": "GET",
                "endpoint": self._endpoint,
                "params": {"id": asset_id},
                "curl": self.curl(asset_id),
            },
            "receipt": _receipt_fields(response.receipt),
            "excerpt": excerpt,
        }


def _receipt_fields(receipt) -> dict:
    fields = ("fetched_at", "http_status", "credit_count", "error_code", "error_message", "sha256", "bytes")
    return {name: getattr(receipt, name) for name in fields}


def basic_refresh_need(cfg: dict) -> dict:
    """Credits the live call must leave for the rest of the month once the key is on Basic (ADR 0032).

    Refreshes: one a day from `refresh.basic_from` to the monthly reset (the first day of the next month, 00:00 UTC),
    rounded up, each spending at most `refresh.basic_daily_credit_budget`. Live calls: what they can spend between two
    `/v1/key/info` checks at `proof.global_per_minute` (1 credit a call). `room` = what the live call has on the first
    day of Basic, from `proof.basic_monthly_credits - proof.month_used_at_basic - floor`.
    """
    start = cfgmod.parse_utc(cfgmod.get(cfg, "refresh.basic_from"))
    reset = datetime(start.year + start.month // 12, start.month % 12 + 1, 1, tzinfo=start.tzinfo)
    runs = -(-int((reset - start).total_seconds()) // 86400)
    refresh = runs * cfgmod.get(cfg, "refresh.basic_daily_credit_budget")
    checks = cfgmod.get(cfg, "proof.global_per_minute") * cfgmod.get(cfg, "proof.key_info_seconds") // 60
    floor = cfgmod.get(cfg, "proof.shutdown_below_monthly_credits")
    left = cfgmod.get(cfg, "proof.basic_monthly_credits") - cfgmod.get(cfg, "proof.month_used_at_basic")
    return {
        "runs": runs,
        "refresh": refresh,
        "between_checks": checks,
        "need": refresh + checks,
        "floor": floor,
        "left_at_basic": left,
        "room": left - floor,
    }
