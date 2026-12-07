"""The client search index (PRD K10): one small JSON file per first character, fetched only when the reader types.

Each entry is `[id, symbol, name, status, birth date or "", chain group key]`: what the result list needs to tell
assets with the same symbol apart, and nothing else from the catalogue.

The id index (`search.id_dir`, ADR 0030) holds one file per block of `search.id_bucket` ids, each row in
`catalogue.ID_FIELDS` order: the client-rendered asset page `/aset/?id=<id>` reads the one file its id falls in.

The life index (`life_table.index_dir`, ADR 0031), built only with the life table, has the same blocks; each row is
`[id, first ranked YYYY-MM, last ranked YYYY-MM, months, state (now | recent | gone), 1 if in the first snapshot]`,
followed, for an asset without a static page, by its monthly ranks from its first to its last ranked month (0 where
missing, ADR 0034): the client page draws its rank chart from them. Static pages draw theirs at build time.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from aktuari import config
from aktuari.catalogue import Assets


def _text(rows: list[list]) -> str:
    return json.dumps({"rows": rows}, ensure_ascii=False, separators=(",", ":")) + "\n"


def render(assets: Assets, life=None) -> dict[str, str]:
    """File key (a shard key, or `<id_dir>/<bucket>` for the id index) -> file text."""
    files = {key: _text(rows) for key, rows in assets.shards().items()}
    id_dir = config.get(assets.cfg, "search.id_dir")
    files.update({f"{id_dir}/{bucket}": _text(rows) for bucket, rows in assets.id_shards().items()})
    if life is not None:
        life_dir, size = config.get(assets.cfg, "life_table.index_dir"), config.get(assets.cfg, "search.id_bucket")
        buckets: dict[int, list] = {}
        for asset_id in sorted(life.by_id):
            s = life.spell(asset_id)
            row = [asset_id, s["first"], s["last"], s["months"], s["state"], int(s["before"])]
            ranks = life.ranks.series(asset_id)
            listed = assets.by_id.get(asset_id)
            if ranks and not (listed and assets.has_page(listed)):
                row.append(ranks[1])
            buckets.setdefault(asset_id // size, []).append(row)
        files.update({f"{life_dir}/{bucket}": _text(rows) for bucket, rows in buckets.items()})
    return files


def version(files: dict[str, str]) -> str:
    """One content hash for the whole index, so a rebuilt index is never read from a stale cache."""
    digest = hashlib.sha256()
    for key in sorted(files):
        digest.update(key.encode() + b"\0" + files[key].encode("utf-8"))
    return digest.hexdigest()[:12]


def write(files: dict[str, str], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for key, text in files.items():
        path = folder / f"{key}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
