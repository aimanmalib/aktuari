"""Command line: python -m aktuari <command>. Command names follow the project plan (Malay verbs)."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from aktuari import __version__, config, i18n

EXIT_NO_KEY = 2  # deploy/refresh.sh treats 2 as "skipped"

COMMANDS = {
    "ambil": "fetch CoinMarketCap data into the local store, with a receipt per call",
    "kira": "compute survival curves, confidence intervals and log-rank tests",
    "bina": "build the static site into the site directory",
    "semak": "check config/aktuari.json and that every locale has the same keys",
    "layan": "serve the static site and the live proof endpoint",
}


def cmd_semak(args: argparse.Namespace) -> int:
    try:
        cfg = config.load(args.config)
    except config.ConfigError as exc:
        print(f"config: FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"config: OK ({config.config_path() if args.config is None else args.config})")
    errors = i18n.check(config.get(cfg, "site.locales"))
    for line in errors:
        print(f"locales: FAIL: {line}", file=sys.stderr)
    if errors:
        return 1
    print(f"locales: OK ({', '.join(config.get(cfg, 'site.locales'))})")
    return 0


def cmd_bina(args: argparse.Namespace) -> int:
    from aktuari.site import build

    try:
        cfg = config.load(args.config)
    except config.ConfigError as exc:
        print(f"config: FAIL: {exc}", file=sys.stderr)
        return 1

    source_path = _resolve(
        args.fixture or config.get(cfg, "paths.fixture_model" if args.use_fixture else "paths.model")
    )
    assets_path = _resolve(
        args.catalogue or config.get(cfg, "paths.fixture_catalogue" if args.use_fixture else "paths.catalogue")
    )
    out = _resolve(args.out or config.get(cfg, "paths.site_dir"))
    try:
        document = build.load_model(source_path)
        life = None
        if config.get(cfg, "life_table.enabled"):
            life_path = _resolve(
                config.get(cfg, "paths.fixture_life_table" if args.use_fixture else "paths.life_table")
            )
            life = build.load_life(life_path)
            if life is None:
                print(f"bina: no life table at {life_path.name}: building without it")
        written = build.build(cfg, document, out, assets_document=build.load_catalogue(assets_path), life_document=life)
    except build.BuildError as exc:
        print(f"bina: FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"bina: OK ({len(written)} pages from {source_path.name} into {out})")
    return 0


def cmd_layan(args: argparse.Namespace) -> int:
    import logging
    import os

    from aktuari.proof import Proof
    from aktuari.server import make_server
    from aktuari.store import Store

    try:
        cfg = config.load(args.config)
    except config.ConfigError as exc:
        print(f"config: FAIL: {exc}", file=sys.stderr)
        return 1
    site = _resolve(args.site or config.get(cfg, "paths.site_dir"))
    if not (site / "index.html").is_file():
        print(f"layan: FAIL: {site} has no index.html (run `aktuari bina` first)", file=sys.stderr)
        return 1
    database = _resolve(config.get(cfg, "paths.proof_database"))
    raw_dir = _resolve(config.get(cfg, "paths.proof_raw_dir"))
    key = os.environ.get(config.get(cfg, "api.key_env"), "").strip() or None
    recordings = None
    if args.recorded:
        from aktuari import recorded

        try:
            recordings = recorded.load(cfg)
        except recorded.RecordedError as exc:
            print(f"layan: FAIL: {exc}", file=sys.stderr)
            return 1
    proof = Proof(cfg, key, store_factory=lambda: Store(database, raw_dir), recordings=recordings)
    host = args.host or config.get(cfg, "server.host")
    port = config.get(cfg, "server.port") if args.port is None else args.port
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    server = make_server(cfg, site, proof, host, port)
    mode = "with a key" if key else "without a key (live proof off)"
    if recordings and not key:
        mode += f", {len(recordings)} recorded answers"
    print(f"layan: serving {site} on http://{host}:{server.server_address[1]} {mode}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def _store(cfg: dict):
    from aktuari.store import Store

    return Store(_resolve(config.get(cfg, "paths.database")), _resolve(config.get(cfg, "paths.raw_dir")))


def cmd_ambil(args: argparse.Namespace) -> int:
    import logging
    import os

    from aktuari import fetch, receipts, snapshot
    from aktuari.cmc import Client, CMCError

    try:
        cfg = config.load(args.config)
    except config.ConfigError as exc:
        print(f"config: FAIL: {exc}", file=sys.stderr)
        return 1
    mode = args.mode or config.refresh_mode(cfg, receipts.utc_now())
    key_env = config.get(cfg, "api.key_env")
    key = os.environ.get(key_env, "").strip() or None
    if not key and not args.dry_run:
        print(f"ambil: no key in ${key_env}; nothing fetched", file=sys.stderr)
        return EXIT_NO_KEY
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if args.rankings:
        return _ambil_rankings(args, cfg, key)
    with _store(cfg) as store:
        previous = snapshot.read(store, cfg)
        if args.dry_run:
            summary = fetch.dry_run(cfg, mode, previous)
        else:
            try:
                fetcher = fetch.Fetcher(Client(cfg, key, store=store), cfg, mode)
                summary = fetcher.run_history(previous) if args.history_only else fetcher.run(previous)
            except CMCError as exc:
                print(f"ambil: FAIL: {exc}", file=sys.stderr)
                return 1
    for line in summary.lines():
        print(f"ambil: {line}")
    return 0


def _ambil_rankings(args: argparse.Namespace, cfg: dict, key: str | None) -> int:
    from aktuari import rankings
    from aktuari.cmc import Client, CMCError
    from aktuari.store import Store

    database, raw = (_resolve(config.get(cfg, f"paths.rankings_{name}")) for name in ("database", "raw_dir"))
    with Store(database, raw) as store:
        if args.dry_run:
            summary = rankings.dry_run(store, cfg)
        elif args.probe:
            try:
                rows = rankings.probe(Client(cfg, key, store=store), cfg)
            except CMCError as exc:
                print(f"ambil: FAIL: {exc}", file=sys.stderr)
                return 1
            print(f"ambil: probe {config.get(cfg, 'api.rankings.probe_date')}: {rows} rows after the first page")
            return 0
        else:
            ranker = rankings.Ranker(Client(cfg, key, store=store), cfg)
            try:
                summary = ranker.run()
            except CMCError as exc:
                print(f"ambil: FAIL: {exc}", file=sys.stderr)
                for line in ranker.summary.lines():
                    print(f"ambil: {line}")
                return 1
    for line in summary.lines():
        print(f"ambil: {line}")
    return 0


def cmd_kira(args: argparse.Namespace) -> int:
    from aktuari import compute

    try:
        cfg = config.load(args.config)
    except config.ConfigError as exc:
        print(f"config: FAIL: {exc}", file=sys.stderr)
        return 1
    try:
        with _store(cfg) as store:
            document, assets, snap = compute.compute(store, cfg)
    except compute.ComputeError as exc:
        print(f"kira: FAIL: {exc}", file=sys.stderr)
        return 1
    compute.write_json(_resolve(config.get(cfg, "paths.model")), document)
    compute.write_json(_resolve(config.get(cfg, "paths.catalogue")), assets)
    counts = document["counts"]
    statuses = ", ".join(f"{name} {n}" for name, n in counts["by_status"].items())
    print(
        f"kira: OK snapshot {snap.snapshot_at}: {counts['assets']} assets ({statuses}); {counts['used']} on the curve"
    )
    print(
        f"kira: {len(snap.receipts)} receipts, {len(document['findings'])} findings, {snap.duplicates} ids listed twice"
    )
    reasons = Counter(skipped["reason"] for skipped in document["tests_skipped"])
    for reason, count in sorted(reasons.items()):
        print(f"kira: {count} log-rank tests skipped: {reason}")
    table, message = compute.life_table(cfg, assets, _resolve)
    print(f"kira: life table: {'OK' if table else 'SKIPPED'}: {message}")
    return 0


def _resolve(text: str) -> Path:
    return Path(text) if Path(text).is_absolute() else config.ROOT / text


HANDLERS = {"ambil": cmd_ambil, "kira": cmd_kira, "semak": cmd_semak, "bina": cmd_bina, "layan": cmd_layan}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aktuari", description="Survival tables for the CoinMarketCap catalogue.")
    parser.add_argument("--version", action="version", version=f"aktuari {__version__}")
    parser.add_argument("--config", default=None, help="path to the config file (default: config/aktuari.json)")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")
    commands = {name: sub.add_parser(name, help=summary, description=summary) for name, summary in COMMANDS.items()}
    bina = commands["bina"]
    bina.add_argument(
        "--fixture",
        dest="use_fixture",
        action="store_true",
        help="build from the offline fixtures (config paths.fixture_model and paths.fixture_catalogue)",
    )
    bina.add_argument("--model", dest="fixture", default=None, help="build from this model JSON file")
    bina.add_argument("--catalogue", default=None, help="build asset pages from this catalogue JSON file")
    bina.add_argument("--out", default=None, help="output folder (default: config paths.site_dir)")
    ambil = commands["ambil"]
    ambil.add_argument(
        "--mode",
        "--mod",
        choices=("event", "basic"),
        default=None,
        help="event = info for every id; basic = changed ids within the daily credit budget "
        "(default: from config refresh.basic_from)",
    )
    ambil.add_argument(
        "--dry-run",
        "--kering",
        action="store_true",
        help="send nothing: plan the calls from the stored snapshot and estimate credits (config api.credits)",
    )
    ambil.add_argument(
        "--history-only",
        "--sejarah",
        action="store_true",
        help="fetch only the historical listings not yet stored (config api.listings_historical), nothing else",
    )
    ambil.add_argument(
        "--rankings",
        "--kedudukan",
        action="store_true",
        help="fetch only the monthly rankings at full depth (config api.rankings) into their own store",
    )
    ambil.add_argument(
        "--probe",
        action="store_true",
        help="with --rankings: one call for the rows after the first page on api.rankings.probe_date, nothing else",
    )
    layan = commands["layan"]
    layan.add_argument("--site", default=None, help="site folder to serve (default: config paths.site_dir)")
    layan.add_argument("--host", default=None, help="address to bind (default: config server.host)")
    layan.add_argument("--port", type=int, default=None, help="port (default: config server.port; 0 = any free port)")
    layan.add_argument(
        "--recorded",
        action="store_true",
        help="offline demo: with no key, answer /api/bukti for the ids in config proof.recorded, labelled cached",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return HANDLERS[args.command](args)
