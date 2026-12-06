"""Report on the monthly rankings store (ADR 0028), read-only: dates fetched, pages, rows per date, and credits as
reported by the receipts. Rows are counted from the stored bodies after checking each body's SHA-256.

    python3 tools/rankings_report.py [--config path] [--markdown]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aktuari import config, rankings  # noqa: E402
from aktuari.store import Store  # noqa: E402


def report(cfg: dict) -> dict:
    database = Path(config.get(cfg, "paths.rankings_database"))
    database = database if database.is_absolute() else config.ROOT / database
    raw = Path(config.get(cfg, "paths.rankings_raw_dir"))
    raw = raw if raw.is_absolute() else config.ROOT / raw
    if not database.exists():
        raise SystemExit(f"no rankings store at {database}")
    # Open read-only first so a wrong path never creates an empty database.
    sqlite3.connect(f"file:{database}?mode=ro", uri=True).close()
    api = config.get(cfg, "api.rankings")
    with Store(database, raw) as store:
        receipts = store.receipts()
        pages, refused, spent = rankings.stored_pages(store, cfg)
    per_date: dict[str, dict] = defaultdict(lambda: {"pages": 0, "rows": 0})
    for (day, _start), page in pages.items():
        per_date[day]["pages"] += 1
        per_date[day]["rows"] += page.rows
    done = [d for d in rankings.month_dates(cfg) if rankings.next_start(cfg, d, pages) is None]
    by_endpoint: dict[str, dict] = defaultdict(lambda: {"calls": 0, "http_200": 0, "credits": 0})
    for receipt in receipts:
        row = by_endpoint[receipt.endpoint]
        row["calls"] += 1
        row["http_200"] += int(receipt.http_status == 200)
        row["credits"] += receipt.credit_count or 0
    check = store_check = None
    for receipt in receipts:
        if receipt.endpoint == api["info_check"]["path"] and receipt.http_status == 200:
            store_check = receipt
    if store_check is not None:
        check = {"sha12": store_check.sha256[:12], "credits": store_check.credit_count}
    return {
        "dates_wanted": len(rankings.month_dates(cfg)),
        "dates_done": len(done),
        "pages_200": len(pages),
        "refused": sorted(refused),
        "credits_from_receipts": spent,
        "by_endpoint": dict(by_endpoint),
        "per_date": {d: per_date[d] for d in sorted(per_date)},
        "info_check": check,
    }


def markdown(found: dict) -> str:
    lines = ["| Date | Pages | Rows |", "|---|---:|---:|"]
    lines += [f"| {d} | {v['pages']} | {v['rows']:,} |" for d, v in found["per_date"].items()]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default=None)
    parser.add_argument("--markdown", action="store_true", help="print the per-date table as Markdown")
    args = parser.parse_args(argv)
    found = report(config.load(args.config))
    if args.markdown:
        print(markdown(found))
    else:
        print(json.dumps({k: v for k, v in found.items() if k != "per_date"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
