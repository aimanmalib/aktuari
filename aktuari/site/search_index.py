"""The client search index (PRD K10): one small JSON file per first character, fetched only when the reader types.

Each entry is `[id, symbol, name, status, birth date or "", chain group key]`: what the result list needs to tell
assets with the same symbol apart, and nothing else from the catalogue. With the life table, two more fields follow:
the asset's rank in the latest monthly ranking and that month (`YYYY-MM`), or `0, ""` when it is not ranked in that
month (never ranked, or no longer). The client orders results by them (ADR 0040). A third follows: the share of assets
at its rank and age that left the ranking within a year, as its card prints it (ADR 0041; an asset ranked in the first
monthly ranking at its least age, ADR 0049), or "".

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

from aktuari import config, rank_hazard
from aktuari.catalogue import Assets
from aktuari.site.pages_rankbands import pct


def _text(rows: list[list]) -> str:
    return json.dumps({"rows": rows}, ensure_ascii=False, separators=(",", ":")) + "\n"


def _rank_now(life, asset_id: int, table: dict | None) -> list:
    """[rank, YYYY-MM, rate] in the latest ranked month, or [0, "", ""] when the asset is not in that month's
    ranking. The rate is its rank band x age cell (ADR 0041) as printed on its card, "" without a number."""
    facts = life.ranks.facts(asset_id)
    if facts is None or not facts["ranked_now"] or not facts["last_rank"]:
        return [0, "", ""]
    spell = life.spell(asset_id)
    cell = None
    if table and spell and spell["state"] == "now":  # first-ranking assets at their least age (ADR 0049)
        cell = rank_hazard.lookup(table, facts["last_rank"], spell["months"] - 1)
    return [facts["last_rank"], facts["last_month"], pct(cell["rate"]) if cell else ""]


def render(assets: Assets, life=None) -> dict[str, str]:
    """File key (a shard key, or `<id_dir>/<bucket>` for the id index) -> file text."""
    shards = assets.shards()
    if life is not None:
        if not hasattr(life, "rank_bands"):  # the same cached table as aktuari.site.pages_rankbands.found
            life.rank_bands = rank_hazard.compute(life.doc, assets.cfg)
        table = life.rank_bands
        shards = {key: [row + _rank_now(life, row[0], table) for row in rows] for key, rows in shards.items()}
    files = {key: _text(rows) for key, rows in shards.items()}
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
