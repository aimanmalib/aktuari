"""Recorded proof answers for the offline demo (`aktuari layan --recorded`, plan J0).

With no API key the live proof cannot call CoinMarketCap. For the demo, `/api/bukti/<id>` can instead answer from one
committed keyless response (`proof.recorded.response`), using the receipt it was fetched under
(`proof.recorded.receipts`, row `proof.recorded.receipt_name`). The answer keeps the request that was really made (for
example `symbol=PEPE`, not `id=`), is labelled `source: cached`, `reason: recorded`, and its age counts from the
receipt's fetch time. Ids that are not in the recording get the normal `no_key` reply. The committed file must still
match the receipt's `fixture_sha256`, so an edited fixture is refused rather than shown as a CoinMarketCap answer.
"""

from __future__ import annotations

import hashlib
import json
import shlex
import urllib.parse
from datetime import UTC, datetime
from pathlib import Path

from aktuari import config as cfgmod

RECORDED = "recorded"
RECEIPT_FIELDS = ("fetched_at", "http_status", "credit_count", "error_code", "error_message", "sha256", "bytes")


class RecordedError(Exception):
    """The recording is missing, does not match its receipt, or holds no usable records."""


def load(cfg: dict, root: Path | None = None) -> dict[str, dict]:
    """{asset id: answer document without source/reason/age} from the recording named in the config."""
    root = cfgmod.ROOT if root is None else root
    response_path = _resolve(root, cfgmod.get(cfg, "proof.recorded.response"))
    receipts_path = _resolve(root, cfgmod.get(cfg, "proof.recorded.receipts"))
    name = cfgmod.get(cfg, "proof.recorded.receipt_name")
    try:
        body = response_path.read_bytes()
        receipts = json.loads(receipts_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RecordedError(f"cannot read the recording: {exc}") from exc
    # Refused calls keep their row with the same name and no file; the recording is the row that wrote the file.
    receipt = next(
        (r for r in receipts if isinstance(r, dict) and r.get("name") == name and r.get("file") == response_path.name),
        None,
    )
    if receipt is None:
        raise RecordedError(f"no receipt named {name!r} for {response_path.name} in {receipts_path.name}")
    if hashlib.sha256(body).hexdigest() != receipt.get("fixture_sha256"):
        raise RecordedError(f"{response_path.name} does not match the fixture_sha256 of receipt {name!r}")
    if receipt.get("endpoint") != cfgmod.get(cfg, "proof.endpoint"):
        raise RecordedError(
            f"receipt {name!r} is for {receipt.get('endpoint')}, not {cfgmod.get(cfg, 'proof.endpoint')}"
        )
    try:
        data = json.loads(body).get("data")
    except (ValueError, AttributeError) as exc:
        raise RecordedError(f"{response_path.name} is not a CoinMarketCap response: {exc}") from exc
    request = _request(cfg, receipt)
    recording = {"file": response_path.name, "fixture_sha256": receipt["fixture_sha256"], "mode": receipt.get("mode")}
    fields = list(cfgmod.get(cfg, "proof.excerpt_fields"))
    answers: dict[str, dict] = {}
    for record in _records(data):
        asset_id = str(record["id"])
        answers[asset_id] = {
            "id": asset_id,
            "request": request,
            "receipt": {field: receipt.get(field) for field in RECEIPT_FIELDS},
            "excerpt": {field: record.get(field) for field in fields},
            "recording": recording,
        }
    if not answers:
        raise RecordedError(f"{response_path.name} holds no records with an id")
    return answers


def answer(document: dict, now: datetime | None = None) -> dict:
    """The reply for one recorded document, labelled cached/recorded with its age from the receipt's fetch time."""
    now = datetime.now(UTC) if now is None else now
    fetched = cfgmod.parse_utc(document["receipt"]["fetched_at"])
    return {
        **document,
        "source": "cached",
        "reason": RECORDED,
        "age_seconds": max(0, int((now - fetched).total_seconds())),
    }


def _request(cfg: dict, receipt: dict) -> dict:
    base = cfgmod.get(cfg, "api.keyless_base_url" if receipt.get("mode") == "keyless" else "api.base_url").rstrip("/")
    params = dict(receipt.get("params") or {})
    url = f"{base}{receipt['endpoint']}?{urllib.parse.urlencode(params)}"
    curl = f"curl -sS {shlex.quote(url)}"
    if receipt.get("mode") != "keyless":
        curl = (
            f'curl -sS -H "{cfgmod.get(cfg, "api.key_header")}: ${cfgmod.get(cfg, "api.key_env")}" {shlex.quote(url)}'
        )
    return {"method": "GET", "endpoint": receipt["endpoint"], "params": params, "curl": curl}


def _records(data) -> list[dict]:
    """Records from an info `data` object: keyed by id ({"1": {...}}) or by symbol ({"PEPE": [{...}, ...]})."""
    if not isinstance(data, dict):
        return []
    out: list[dict] = []
    for value in data.values():
        for record in value if isinstance(value, list) else [value]:
            if isinstance(record, dict) and isinstance(record.get("id"), int) and not isinstance(record["id"], bool):
                out.append(record)
    return out


def _resolve(root: Path, text: str) -> Path:
    return Path(text) if Path(text).is_absolute() else root / text
