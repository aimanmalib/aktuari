"""CSV downloads of derived statistics only (PRD K18): life tables per group and the fate table. No asset rows."""

from __future__ import annotations

import csv
import io

CURVE_COLUMNS = ("dimension", "group", "n", "months", "still_observed", "survival", "lower", "upper")
FATE_COLUMNS = ("snapshot_date", "top_n", "active", "inactive", "untracked", "unknown", "still_in_top")


def _write(columns: tuple[str, ...], rows: list[tuple]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return buffer.getvalue()


def curves(model: dict) -> str:
    """Every drawn curve's life table: the whole catalogue first, then each group with a curve."""
    curves_out = [("all", "all", model["overall"])]
    for dimension, summary in model["groups"].items():
        curves_out += [(dimension, e["key"], e["curve"]) for e in summary["groups"] if e["curve"] is not None]
    rows = [
        (dimension, key, curve["n"], r["months"], r["at_risk"], r["survival"], r["lower"], r["upper"])
        for dimension, key, curve in curves_out
        for r in curve["table"]
    ]
    return _write(CURVE_COLUMNS, rows)


def fate(model: dict) -> str | None:
    table = model["fate"]
    if table is None:
        return None
    rows = [
        (r["date"], r["n"], r["active"], r["inactive"], r["untracked"], r["unknown"], r["still_top"])
        for r in table["rows"]
    ]
    return _write(FATE_COLUMNS, rows)


def files(model: dict) -> dict[str, str]:
    """File name -> CSV text, for the files the model can fill."""
    out = {"curves.csv": curves(model)}
    fate_csv = fate(model)
    if fate_csv is not None:
        out["fate.csv"] = fate_csv
    return out
