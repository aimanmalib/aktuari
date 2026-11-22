"""CoinMarketCap API client: standard library only, paced, retried with back-off, one receipt per HTTP exchange.

The key is read from the environment variable named in config (`api.key_env`) and sent only in the header named in
config (`api.key_header`). It never appears in receipts, logs, raw files or exceptions (a response that echoes it
is stored with the key replaced, and the receipt hashes that stored body). Without a key the client uses
the keyless `/public-api` surface, at most one call per `api.keyless_min_interval_seconds` and at most
`api.keyless_max_calls_per_run` calls per client.
"""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from aktuari import config as cfgmod
from aktuari import receipts
from aktuari.receipts import Receipt

log = logging.getLogger("aktuari.cmc")

KEYED = "keyed"
KEYLESS = "keyless"


class CMCError(RuntimeError):
    """A call that did not end in HTTP 200. `receipt` is the last attempt's receipt (None if no call was sent)."""

    def __init__(self, message: str, receipt: Receipt | None = None):
        super().__init__(message)
        self.receipt = receipt


@dataclass(frozen=True)
class Response:
    receipt: Receipt
    body: bytes

    def json(self) -> dict:
        return json.loads(self.body.decode("utf-8"))


class Client:
    def __init__(
        self,
        cfg: dict,
        key: str | None,
        *,
        store=None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = receipts.utc_now,
        opener: Callable = urllib.request.urlopen,
    ):
        api = cfgmod.get(cfg, "api")
        self._key = key or None
        self.mode = KEYED if self._key else KEYLESS
        self.base_url = (api["base_url"] if self._key else api["keyless_base_url"]).rstrip("/")
        self._interval = float(api["keyed_min_interval_seconds" if self._key else "keyless_min_interval_seconds"])
        self._timeout = float(api["timeout_seconds"])
        self._header = api["key_header"]
        self._user_agent = api["user_agent"]
        retry = api["retry"]
        self._max_attempts = int(retry["max_attempts"])
        self._backoff = float(retry["backoff_seconds"])
        self._factor = float(retry["backoff_factor"])
        self._retry_statuses = frozenset(retry["statuses"])
        self._stop_codes = frozenset(retry["stop_error_codes"])
        self._call_cap = int(api["keyless_max_calls_per_run"]) if self.mode == KEYLESS else None
        self.store = store
        self._sleep, self._clock, self._now, self._open = sleep, clock, now, opener
        self._last_sent: float | None = None
        self.calls_sent = 0

    @classmethod
    def from_env(cls, cfg: dict, **kwargs) -> Client:
        """Keyed when the environment variable named by `api.key_env` is set and non-empty, keyless otherwise."""
        return cls(cfg, os.environ.get(cfgmod.get(cfg, "api.key_env"), "").strip() or None, **kwargs)

    def get(self, path: str, params: dict | None = None) -> Response:
        """GET `path` with `params`. Returns on HTTP 200; raises CMCError after the last failed attempt."""
        params = dict(params or {})
        delay = self._backoff
        last: Receipt | None = None
        for attempt in range(1, self._max_attempts + 1):
            sent_at, status, body, retry_after = self._send(path, params)
            body = self._redact(body)
            last = self._record(path, params, status, body, attempt, sent_at)
            if status == 200:
                return Response(last, body)
            retryable = (status == 0 or status in self._retry_statuses) and last.error_code not in self._stop_codes
            if not retryable or attempt == self._max_attempts:
                break
            wait = max(delay, retry_after or 0.0)
            log.info("retrying %s in %.1f s (attempt %d gave HTTP %d)", path, wait, attempt, status)
            self._sleep(wait)
            delay *= self._factor
        detail = f"error_code {last.error_code}: {last.error_message}" if last.error_code else "no status message"
        raise CMCError(f"{path}: HTTP {last.http_status} after {last.attempt} attempt(s), {detail}", last)

    def _redact(self, body: bytes) -> bytes:
        """Responses should never contain the key; if one ever echoes it, it is replaced before storing or hashing."""
        if self._key and self._key.encode() in body:
            return body.replace(self._key.encode(), receipts.REDACTED.encode())
        return body

    def _pace(self) -> None:
        if self._last_sent is not None:
            remaining = self._interval - (self._clock() - self._last_sent)
            if remaining > 0:
                self._sleep(remaining)
        self._last_sent = self._clock()

    def _send(self, path: str, params: dict) -> tuple[datetime, int, bytes, float | None]:
        """(time the request was sent, HTTP status or 0 on a network error, body, Retry-After seconds)."""
        if self._call_cap is not None and self.calls_sent >= self._call_cap:
            raise CMCError(f"{path}: keyless call cap of {self._call_cap} per run reached; no call sent")
        query = urllib.parse.urlencode(sorted(params.items()))
        url = f"{self.base_url}{path}" + (f"?{query}" if query else "")
        headers = {"Accept": "application/json", "User-Agent": self._user_agent}
        if self._key:
            headers[self._header] = self._key
        request = urllib.request.Request(url, headers=headers, method="GET")  # noqa: S310 (https base URL from config)
        self._pace()
        sent_at = self._now()
        self.calls_sent += 1
        try:
            with self._open(request, timeout=self._timeout) as reply:
                return sent_at, reply.status, reply.read(), None
        except urllib.error.HTTPError as exc:
            body = exc.read() if exc.fp is not None else b""
            return sent_at, exc.code, body, _retry_after(exc.headers.get("Retry-After") if exc.headers else None)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            log.warning("network error on %s: %s", path, type(exc).__name__)
            return sent_at, 0, b"", None

    def _record(self, path: str, params: dict, status: int, body: bytes, attempt: int, sent_at: datetime) -> Receipt:
        receipt = receipts.make(
            endpoint=path,
            params=params,
            http_status=status,
            body=body,
            mode=self.mode,
            attempt=attempt,
            fetched_at=sent_at,
            secret=self._key,
        )
        if self.store is not None:
            receipt = self.store.save(receipt, body)
        log.info(
            "%s %s %s -> HTTP %d credit_count=%s sha256=%s",
            self.mode,
            path,
            json.dumps(receipt.params, sort_keys=True),
            status,
            receipt.credit_count,
            receipt.sha256[:12],
        )
        return receipt


def _retry_after(value: str | None) -> float | None:
    try:
        return max(0.0, float(value)) if value else None
    except ValueError:
        return None
