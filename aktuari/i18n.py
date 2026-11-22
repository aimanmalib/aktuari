"""Interface strings: locales/<code>.json. Every locale must carry the same keys with non-empty text."""

from __future__ import annotations

import json
from pathlib import Path

from aktuari.config import ROOT

LOCALES_DIR = ROOT / "locales"


def flatten(tree: dict, prefix: str = "") -> dict[str, str]:
    """Nested strings -> {'nav.home': 'Home', ...}."""
    flat: dict[str, str] = {}
    for key, value in tree.items():
        if isinstance(value, dict):
            flat.update(flatten(value, f"{prefix}{key}."))
        else:
            flat[f"{prefix}{key}"] = value
    return flat


def load(code: str, directory: Path = LOCALES_DIR) -> dict[str, str]:
    return flatten(json.loads((directory / f"{code}.json").read_text(encoding="utf-8")))


def parity_errors(locales: dict[str, dict[str, str]]) -> list[str]:
    """Keys missing from a locale, keys present in only one locale, and empty or non-string values."""
    errors: list[str] = []
    every_key = set().union(*(set(strings) for strings in locales.values())) if locales else set()
    for code, strings in sorted(locales.items()):
        for key in sorted(every_key - set(strings)):
            errors.append(f"{code}: missing key {key}")
        for key, value in sorted(strings.items()):
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{code}: empty or non-text value for {key}")
    return errors


def check(codes: list[str], directory: Path = LOCALES_DIR) -> list[str]:
    loaded: dict[str, dict[str, str]] = {}
    errors: list[str] = []
    for code in codes:
        try:
            loaded[code] = load(code, directory)
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{code}: cannot read locale file ({exc})")
    return errors + parity_errors(loaded)
