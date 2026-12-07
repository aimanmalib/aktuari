"""CSV downloads of derived statistics only (PRD K18): the inactive share per group and the fate table.

No asset rows: a group too small for a share keeps only its counts."""

from __future__ import annotations

import csv
import io

SHARE_COLUMNS = ("dimension", "group", "n", "inactive", "share_inactive", "lower_95", "upper_95")
FATE_COLUMNS = ("snapshot_date", "top_n", "active", "inactive", "untracked", "unknown", "still_in_top")
RECEIPTS_CSV = "receipts.csv"
RANKINGS_CSV = "rankings-receipts.csv"
RECEIPT_COLUMNS = ("fetched_at", "endpoint", "params", "http_status", "credit_count", "mode", "sha256", "used")


def _write(columns: tuple[str, ...], rows: list[tuple]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return buffer.getvalue()


def shares(model: dict) -> str:
    """The share of assets inactive on CoinMarketCap: the whole catalogue first, then every group. A group too small
    for a share keeps its counts with empty share cells."""
    section = model["share"]
    entries = [("all", "all", section["overall"])]
    entries += [(dimension, row["key"], row) for dimension, rows in section["groups"].items() for row in rows]
    rows = [
        (dimension, key, r["n"], r["inactive"], _blank(r["share"]), _blank(r["lower"]), _blank(r["upper"]))
        for dimension, key, r in entries
    ]
    return _write(SHARE_COLUMNS, rows)


def _blank(value: float | None) -> float | str:
    return "" if value is None else value


def fate(model: dict) -> str | None:
    table = model["fate"]
    if table is None:
        return None
    rows = [
        (r["date"], r["n"], r["active"], r["inactive"], r["untracked"], r["unknown"], r["still_top"])
        for r in table["rows"]
    ]
    return _write(FATE_COLUMNS, rows)


def receipts(model: dict) -> str:
    """Every stored call in time order: the same columns as the receipts page, which shows only the newest calls of
    each endpoint. Call metadata only, never a response body (PRD K18) and never the key (it is not stored)."""
    return _receipt_rows(model["receipts"], set(model["source"]["data_receipts"]))


def rankings(life: dict) -> str:
    """The calls the life table was read from (ADR 0031), with the same columns as receipts.csv; all are used."""
    endpoint = life["source"]["endpoint"]
    calls = [{**c, "endpoint": endpoint} for c in life["source"].get("calls", [])]
    return _receipt_rows(calls, {c["sha256"] for c in calls})


def _receipt_rows(receipts: list[dict], used: set) -> str:
    rows = [
        (
            r.get("fetched_at") or "",
            r.get("endpoint") or "",
            "&".join(f"{k}={v}" for k, v in sorted((r.get("params") or {}).items())),
            r.get("http_status"),
            "" if r.get("credit_count") is None else r["credit_count"],
            r.get("mode") or "",
            r.get("sha256") or "",
            int(r.get("sha256") in used),
        )
        for r in sorted(receipts, key=lambda r: r.get("fetched_at") or "")
    ]
    return _write(RECEIPT_COLUMNS, rows)


def files(model: dict, life: dict | None = None) -> dict[str, str]:
    """File name -> CSV text, for the files the model (and the life table, when it is shown) can fill."""
    out = {"shares.csv": shares(model), RECEIPTS_CSV: receipts(model)}
    if life is not None:
        out[RANKINGS_CSV] = rankings(life)
    fate_csv = fate(model)
    if fate_csv is not None:
        out["fate.csv"] = fate_csv
    return out
