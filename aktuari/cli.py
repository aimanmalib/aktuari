"""Command line: python -m aktuari <command>. Command names follow the project plan (Malay verbs)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from aktuari import __version__, config, i18n

EXIT_NOT_BUILT = 2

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
        written = build.build(cfg, document, out, assets_document=build.load_catalogue(assets_path))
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


def _resolve(text: str) -> Path:
    return Path(text) if Path(text).is_absolute() else config.ROOT / text


def cmd_not_built(args: argparse.Namespace) -> int:
    print(f"aktuari {args.command}: not built yet", file=sys.stderr)
    return EXIT_NOT_BUILT


HANDLERS = {"semak": cmd_semak, "bina": cmd_bina, "layan": cmd_layan}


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
    return HANDLERS.get(args.command, cmd_not_built)(args)
