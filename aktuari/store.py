"""Local store: receipts in SQLite and every raw response body as gzip under the raw directory.

Raw bodies are never published (only derived statistics are). The receipts table is what `/resit` lists.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import sqlite3
from dataclasses import replace
from pathlib import Path

from aktuari.receipts import Receipt

SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts (
    id INTEGER PRIMARY KEY,
    endpoint TEXT NOT NULL,
    params TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    http_status INTEGER NOT NULL,
    credit_count INTEGER,
    error_code INTEGER,
    error_message TEXT,
    sha256 TEXT NOT NULL,
    bytes INTEGER NOT NULL,
    mode TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    raw_path TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS receipts_endpoint_time ON receipts (endpoint, fetched_at);
"""

COLUMNS = (
    "endpoint",
    "params",
    "fetched_at",
    "http_status",
    "credit_count",
    "error_code",
    "error_message",
    "sha256",
    "bytes",
    "mode",
    "attempt",
    "raw_path",
)


def endpoint_dir(endpoint: str) -> str:
    """'/v1/cryptocurrency/map' -> 'v1_cryptocurrency_map' (one raw folder per endpoint)."""
    return endpoint.strip("/").replace("/", "_") or "root"


class Store:
    def __init__(self, database: Path | str, raw_dir: Path | str):
        self.database = Path(database)
        self.raw_dir = Path(raw_dir)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.database)
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def save(self, receipt: Receipt, body: bytes) -> Receipt:
        """Write the raw body and its receipt. Returns the receipt with `raw_path` (relative to the raw dir) set."""
        folder = self.raw_dir / endpoint_dir(receipt.endpoint)
        folder.mkdir(parents=True, exist_ok=True)
        stem = receipt.fetched_at.replace(":", "").replace("-", "")
        target = folder / f"{stem}-{receipt.attempt}.json.gz"
        suffix = 1
        while target.exists():
            target = folder / f"{stem}-{receipt.attempt}-{suffix}.json.gz"
            suffix += 1
        target.write_bytes(gzip.compress(body, mtime=0))
        saved = replace(receipt, raw_path=target.relative_to(self.raw_dir).as_posix())
        row = saved.to_dict()
        row["params"] = json.dumps(row["params"], sort_keys=True)
        placeholders = ", ".join("?" for _ in COLUMNS)
        with self._conn:
            self._conn.execute(
                f"INSERT INTO receipts ({', '.join(COLUMNS)}) VALUES ({placeholders})",  # noqa: S608 (fixed column names)
                [row[name] for name in COLUMNS],
            )
        return saved

    def receipts(self, endpoint: str | None = None) -> list[Receipt]:
        """All receipts, oldest first, optionally for one endpoint."""
        query = f"SELECT {', '.join(COLUMNS)} FROM receipts"  # noqa: S608 (fixed column names)
        args: tuple = ()
        if endpoint is not None:
            query += " WHERE endpoint = ?"
            args = (endpoint,)
        rows = self._conn.execute(query + " ORDER BY id", args).fetchall()
        return [_receipt(values) for values in rows]

    def latest_answer(self, endpoint: str, params: dict) -> Receipt | None:
        """The newest successful receipt (HTTP 200, no error code) for one endpoint called with exactly these params."""
        row = self._conn.execute(
            f"SELECT {', '.join(COLUMNS)} FROM receipts"  # noqa: S608 (fixed column names)
            " WHERE endpoint = ? AND params = ? AND http_status = 200 AND COALESCE(error_code, 0) = 0"
            " ORDER BY id DESC LIMIT 1",
            (endpoint, json.dumps(params, sort_keys=True)),
        ).fetchone()
        return None if row is None else _receipt(row)

    def read_raw(self, receipt: Receipt) -> bytes:
        """The exact stored body for a receipt; raises ValueError when it no longer matches the receipt's SHA-256."""
        body = gzip.decompress((self.raw_dir / receipt.raw_path).read_bytes())
        if hashlib.sha256(body).hexdigest() != receipt.sha256:
            raise ValueError(f"raw body does not match receipt sha256: {receipt.raw_path}")
        return body


def _receipt(values: tuple) -> Receipt:
    record = dict(zip(COLUMNS, values, strict=True))
    record["params"] = json.loads(record["params"])
    return Receipt(**record)
