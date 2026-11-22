"""Fetch the small keyless test fixtures listed in config (`fixtures.keyless`) from CoinMarketCap's /public-api.

No API key is used, even when one is set. Calls are paced by the client (one per `api.keyless_min_interval_seconds`)
and capped at `api.keyless_max_calls_per_run`. Each fixture is the exact response body; `receipts.json` holds one
receipt per call and `SOURCE.md` says where and when every file came from. A fixture keeps only the fields Aktuari reads
(`fixtures.keep_fields`, `fixtures.keep_platform_fields`) and the full `status` envelope: less raw CoinMarketCap data
in the repository, and no token contract addresses. The receipt's `sha256` is of the full response as received;
`fixture_sha256` is of the committed file.

    python tools/keyless_fixtures.py [--out DIR] [--only map_inactive,info_pepe] [--interval 60]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aktuari import cmc, config  # noqa: E402
from aktuari.store import Store  # noqa: E402

MAP_PATH = "/v1/cryptocurrency/map"


def plan(cfg: dict, only: set[str] | None = None) -> list[dict]:
    """The calls to make: config entries (optionally only the named ones), with `aux` from `api.map.aux` added to map
    calls (one source of truth).
    """
    calls = []
    for entry in config.get(cfg, "fixtures.keyless"):
        if only and entry["name"] not in only:
            continue
        params = dict(entry["params"])
        if entry["path"] == MAP_PATH:
            params.setdefault("aux", config.get(cfg, "api.map.aux"))
        calls.append({"name": entry["name"], "path": entry["path"], "params": params})
    return calls


def fetch(cfg: dict, out: Path, only: set[str] | None = None, **client_kwargs) -> int:
    """Fetch the planned calls into `out`. Receipts from earlier runs in `out` are kept (failed calls included, as
    evidence of the anonymous limit); a fixture file is only written for HTTP 200."""
    out.mkdir(parents=True, exist_ok=True)
    receipts_file = out / "receipts.json"
    history = json.loads(receipts_file.read_text(encoding="utf-8")) if receipts_file.exists() else []
    records, failed = [], []
    with tempfile.TemporaryDirectory() as tmp, Store(Path(tmp) / "fixtures.sqlite", Path(tmp) / "mentah") as store:
        client = cmc.Client(cfg, None, store=store, **client_kwargs)
        for call in plan(cfg, only):
            try:
                reply = client.get(call["path"], call["params"])
            except cmc.CMCError as exc:
                failed.append(f"{call['name']}: {exc}")
                if exc.receipt is not None:
                    records.append({"name": call["name"], "file": None, **_public(exc.receipt.to_dict())})
                continue
            name = f"{call['name']}.json"
            fixture = project(cfg, reply.body)
            (out / name).write_bytes(fixture)
            record = {"name": call["name"], "file": name, **_public(reply.receipt.to_dict())}
            record["fixture_sha256"] = hashlib.sha256(fixture).hexdigest()
            records.append(record)
    everything = history + records
    receipts_file.write_text(json.dumps(everything, indent=2) + "\n", encoding="utf-8")
    (out / "SOURCE.md").write_text(source_markdown(cfg, everything), encoding="utf-8")
    for line in failed:
        print(f"FAILED {line}", file=sys.stderr)
    print(f"{len(records) - len(failed)} fixture(s) written to {out}, {client.calls_sent} call(s) sent")
    return 1 if failed else 0


def project(cfg: dict, body: bytes) -> bytes:
    """Response body -> fixture bytes: `status` as received, each asset reduced to the configured fields."""
    keep = config.get(cfg, "fixtures.keep_fields")
    keep_platform = config.get(cfg, "fixtures.keep_platform_fields")

    def asset(item):
        if not isinstance(item, dict):
            return item
        reduced = {k: item[k] for k in keep if k in item}
        if isinstance(reduced.get("platform"), dict):
            reduced["platform"] = {k: reduced["platform"][k] for k in keep_platform if k in reduced["platform"]}
        return reduced

    def assets(data):
        if isinstance(data, list):
            return [asset(item) for item in data]
        if isinstance(data, dict):  # info by symbol: {"PEPE": [...]}, or by id: {"1": {...}}
            return {k: assets(v) if isinstance(v, list) else asset(v) for k, v in data.items()}
        return data

    parsed = json.loads(body.decode("utf-8"))
    reduced = {"status": parsed.get("status"), "data": assets(parsed.get("data"))}
    return (json.dumps(reduced, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def _public(receipt: dict) -> dict:
    receipt.pop("raw_path", None)  # temporary store path, meaningless outside this run
    return receipt


def source_markdown(cfg: dict, records: list[dict]) -> str:
    base = config.get(cfg, "api.keyless_base_url")
    lines = [
        "# Keyless fixtures",
        "",
        f"Fetched without an API key from `{base}` by `tools/keyless_fixtures.py`, at most one call every "
        f"{config.get(cfg, 'api.keyless_min_interval_seconds')} s. Each fixture keeps only the fields Aktuari reads "
        "and the full `status` envelope. In `receipts.json`, `sha256` is of the full response as received and "
        "`fixture_sha256` of the committed file. Rows marked (failed) are calls the anonymous limit refused; they are "
        "kept as evidence. "
        "Data: CoinMarketCap API (https://coinmarketcap.com/api/).",
        "",
        "| File | Endpoint | Parameters | Fetched (UTC) | HTTP | credit_count | Response SHA-256 (first 12) |",
        "|---|---|---|---|---|---|---|",
    ]
    for rec in records:
        params = ", ".join(f"`{k}={v}`" for k, v in rec["params"].items()) or "—"
        lines.append(
            f"| {rec['file'] or '(failed)'} | `{rec['endpoint']}` | {params} | {rec['fetched_at']} | "
            f"{rec['http_status']} | {rec['credit_count']} | `{rec['sha256'][:12]}` |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=None, help="output folder (default: fixtures.keyless_dir)")
    parser.add_argument("--only", default="", help="comma-separated fixture names to fetch (default: all)")
    parser.add_argument("--interval", type=float, default=None, help="seconds between calls (never below config)")
    args = parser.parse_args(argv)
    cfg = config.load()
    minimum = config.get(cfg, "api.keyless_min_interval_seconds")
    if args.interval is not None:
        cfg["api"]["keyless_min_interval_seconds"] = max(minimum, args.interval)
    names = {n.strip() for n in args.only.split(",") if n.strip()}
    unknown = names - {e["name"] for e in config.get(cfg, "fixtures.keyless")}
    if unknown:
        parser.error(f"unknown fixture name(s): {', '.join(sorted(unknown))}")
    return fetch(cfg, args.out or ROOT / config.get(cfg, "fixtures.keyless_dir"), names or None)


if __name__ == "__main__":
    sys.exit(main())
