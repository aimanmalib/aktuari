"""The client search index (PRD K10): one small JSON file per first character, fetched only when the reader types.

Each entry is `[id, symbol, name, status, birth date or "", chain group key]`: what the result list needs to tell
assets with the same symbol apart, and nothing else from the catalogue.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from aktuari.catalogue import Assets


def render(assets: Assets) -> dict[str, str]:
    """Shard key -> file text."""
    return {
        key: json.dumps({"rows": rows}, ensure_ascii=False, separators=(",", ":")) + "\n"
        for key, rows in assets.shards().items()
    }


def version(files: dict[str, str]) -> str:
    """One content hash for the whole index, so a rebuilt index is never read from a stale cache."""
    digest = hashlib.sha256()
    for key in sorted(files):
        digest.update(key.encode() + b"\0" + files[key].encode("utf-8"))
    return digest.hexdigest()[:12]


def write(files: dict[str, str], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for key, text in files.items():
        (folder / f"{key}.json").write_text(text, encoding="utf-8")
