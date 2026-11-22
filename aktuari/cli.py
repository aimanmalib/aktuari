"""Command line: python -m aktuari <command>. Command names follow the project plan (Malay verbs)."""

from __future__ import annotations

import argparse
import sys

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
    from pathlib import Path

    from aktuari.site import build

    try:
        cfg = config.load(args.config)
    except config.ConfigError as exc:
        print(f"config: FAIL: {exc}", file=sys.stderr)
        return 1

    def resolve(text: str) -> Path:
        return Path(text) if Path(text).is_absolute() else config.ROOT / text

    source_path = resolve(args.fixture or config.get(cfg, "paths.fixture_model" if args.use_fixture else "paths.model"))
    assets_path = resolve(
        args.catalogue or config.get(cfg, "paths.fixture_catalogue" if args.use_fixture else "paths.catalogue")
    )
    out = resolve(args.out or config.get(cfg, "paths.site_dir"))
    try:
        document = build.load_model(source_path)
        written = build.build(cfg, document, out, assets_document=build.load_catalogue(assets_path))
    except build.BuildError as exc:
        print(f"bina: FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"bina: OK ({len(written)} pages from {source_path.name} into {out})")
    return 0


def cmd_not_built(args: argparse.Namespace) -> int:
    print(f"aktuari {args.command}: not built yet", file=sys.stderr)
    return EXIT_NOT_BUILT


HANDLERS = {"semak": cmd_semak, "bina": cmd_bina}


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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return HANDLERS.get(args.command, cmd_not_built)(args)
