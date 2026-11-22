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


def cmd_not_built(args: argparse.Namespace) -> int:
    print(f"aktuari {args.command}: not built yet", file=sys.stderr)
    return EXIT_NOT_BUILT


HANDLERS = {"semak": cmd_semak}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aktuari", description="Survival tables for the CoinMarketCap catalogue.")
    parser.add_argument("--version", action="version", version=f"aktuari {__version__}")
    parser.add_argument("--config", default=None, help="path to the config file (default: config/aktuari.json)")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")
    for name, summary in COMMANDS.items():
        sub.add_parser(name, help=summary, description=summary)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return HANDLERS.get(args.command, cmd_not_built)(args)
