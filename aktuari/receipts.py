"""Receipts: one record per CoinMarketCap call, so every published number can be traced back to a real response.

A receipt holds the endpoint, the query parameters (never the API key), the UTC time the request was sent, the HTTP
status, the `credit_count` CoinMarketCap reported, and the SHA-256 of the exact response body that was stored.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

# Query parameter names that could carry a key. CoinMarketCap accepts the key as a query parameter too; this client
# sends it only as a header, and these names are dropped from receipts in case a caller passes one by mistake.
SECRET_PARAM_NAMES = frozenset({"cmc_pro_api_key", "api_key", "apikey", "key"})
REDACTED = "[redacted]"


@dataclass(frozen=True)
class Receipt:
    endpoint: str
    params: dict
    fetched_at: str
    http_status: int
    credit_count: int | None
    error_code: int | None
    error_message: str | None
    sha256: str
    bytes: int
    mode: str
    attempt: int
    raw_path: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def utc_now() -> datetime:
    return datetime.now(UTC)


def format_time(moment: datetime) -> str:
    """Aware datetime -> '2026-11-22T15:04:05.123456Z'."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def clean_params(params: dict, secret: str | None = None) -> dict:
    """Query parameters safe to store: secret-looking names dropped, any value equal to the key replaced."""
    cleaned = {}
    for name, value in sorted(params.items()):
        if name.lower() in SECRET_PARAM_NAMES:
            continue
        text = str(value)
        cleaned[name] = REDACTED if secret and secret in text else text
    return cleaned


def parse_status(body: bytes) -> tuple[int | None, int | None, str | None]:
    """(credit_count, error_code, error_message) from the standard CoinMarketCap `status` envelope, if present."""
    try:
        status = json.loads(body.decode("utf-8")).get("status")
    except (ValueError, UnicodeDecodeError, AttributeError):
        return None, None, None
    if not isinstance(status, dict):
        return None, None, None
    return _int_or_none(status.get("credit_count")), _int_or_none(status.get("error_code")), status.get("error_message")


def _int_or_none(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value)
    return None


def make(
    *,
    endpoint: str,
    params: dict,
    http_status: int,
    body: bytes,
    mode: str,
    attempt: int,
    fetched_at: datetime,
    secret: str | None = None,
) -> Receipt:
    """Build the receipt for one HTTP exchange. `secret` is the API key, used only to keep it out of the record."""
    credit_count, error_code, error_message = parse_status(body)
    if secret and error_message and secret in error_message:
        error_message = error_message.replace(secret, REDACTED)
    return Receipt(
        endpoint=endpoint,
        params=clean_params(params, secret),
        fetched_at=format_time(fetched_at),
        http_status=http_status,
        credit_count=credit_count,
        error_code=error_code,
        error_message=error_message,
        sha256=hashlib.sha256(body).hexdigest(),
        bytes=len(body),
        mode=mode,
        attempt=attempt,
    )
