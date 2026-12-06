"""The asset catalogue: one row per asset with only the fields the search and asset pages show (PRD K10, K18).

`aktuari kira` will write it next to the model; `tools/make_site_fixture.py` writes the offline fixture. Unlike the
model, it holds per-asset rows, so the site publishes it only as asset pages and a symbol/name search index, never as
a download. A row keeps the asset's group keys so the site can link each asset to the shares of its groups.
"""

from __future__ import annotations

import bisect
from collections import Counter, defaultdict
from collections.abc import Callable
from datetime import date

from aktuari import config, share
from aktuari.cohorts import Grouper

SCHEMA_VERSION = 2  # 2: `birth` is the share birth date (`share.birth_field`), not the first data point
FIELDS = ("id", "symbol", "name", "status", "birth", "birth_source", "last", "quarter", "tag", "chain")
OTHER_SHARD = "other"


def shard_key(text: str) -> str:
    """The search shard of a symbol or name: its first character a-z or 0-9, or 'other' (PRD K10)."""
    first = text.strip()[:1].lower()
    return first if first.isascii() and first.isalnum() else OTHER_SHARD


def shard_keys() -> list[str]:
    return [chr(c) for c in range(ord("a"), ord("z") + 1)] + [str(d) for d in range(10)] + [OTHER_SHARD]


def _day(text: str | None, parse: Callable) -> str | None:
    return parse(text).date().isoformat() if text else None


def build(assets: list[dict], cfg: dict, *, snapshot_at: str, source_kind: str, parse: Callable) -> dict:
    """Asset records (as for aktuari.model.build, plus `symbol` and `name`) -> the catalogue document."""
    # Dated the way the share dates them (ADR 0004): the quarter on an asset page is the quarter whose share it joins.
    dated = share.dated(assets)
    grouper = Grouper.from_assets(dated, cfg, parse)  # same ranking as the model
    birth_field = config.get(cfg, "share.birth_field")
    rows = []
    for asset in sorted(dated, key=lambda a: a["id"]):
        keys = grouper.keys(asset)
        rows.append(
            [
                asset["id"],
                asset.get("symbol") or "",
                asset.get("name") or "",
                asset.get("status"),
                _day(asset.get("birth"), parse),
                birth_field if asset.get("birth") else None,
                _day(asset.get("last"), parse),
                keys["quarter"],
                keys["tag"],
                keys["chain"],
            ]
        )
    return {
        "schema": SCHEMA_VERSION,
        "snapshot_at": snapshot_at,
        "source_kind": source_kind,
        "fields": list(FIELDS),
        "rows": rows,
    }


def check(document: dict) -> list[str]:
    """Shape problems in a catalogue document; an empty list means the site builder can render it."""
    if document.get("schema") != SCHEMA_VERSION:
        return [f"schema: expected {SCHEMA_VERSION}, got {document.get('schema')!r}"]
    if document.get("fields") != list(FIELDS):
        return [f"fields: expected {list(FIELDS)}"]
    errors = [f"missing key: {k}" for k in ("snapshot_at", "source_kind", "rows") if k not in document]
    if not errors:
        bad = [i for i, row in enumerate(document["rows"]) if len(row) != len(FIELDS)]
        errors += [f"row {i}: expected {len(FIELDS)} values" for i in bad[:5]]
    return errors


class Assets:
    """Catalogue rows by id, and each asset's most similar assets: the same birth quarter, primary tag and chain
    group, the closest start dates first (PRD K10). Only assets the shares count, and that have a page, can be similar
    to another. Assets whose status is not in `assets.page_statuses` are found by search but get no page (ADR 0015)."""

    def __init__(self, document: dict, cfg: dict):
        self.cfg = cfg
        self.rows = [dict(zip(FIELDS, row, strict=True)) for row in document["rows"]]
        self.by_id = {row["id"]: row for row in self.rows}
        self.count = config.get(cfg, "assets.similar_count")
        excluded = set(config.get(cfg, "share.excluded_statuses"))
        self.page_statuses = frozenset(config.get(cfg, "assets.page_statuses"))
        peers: dict[tuple, list[tuple[str, int]]] = defaultdict(list)
        self._left_out: Counter = Counter()
        for row in self.rows:
            if row["birth"] and row["quarter"] and row["status"] in excluded:
                self._left_out[("quarter", row["quarter"])] += 1
                self._left_out[("group", *self._group(row))] += 1
            elif row["birth"] and row["quarter"] and self.has_page(row):
                peers[self._group(row)].append((row["birth"], row["id"]))
        for members in peers.values():
            members.sort()
        self._peers = peers
        self._symbols: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        active = config.get(cfg, "census.active_status")
        for row in self.rows:
            seen = self._symbols[row["symbol"].strip().upper()]
            seen[0] += 1
            seen[1] += row["status"] == active

    def symbol_peers(self, asset_id: int) -> tuple[int, int]:
        """(other assets with the same symbol, how many of them are active), compared without case (ADR 0029)."""
        row = self.by_id[asset_id]
        n, active = self._symbols.get(row["symbol"].strip().upper(), (1, 0))
        mine = row["status"] == config.get(self.cfg, "census.active_status")
        return n - 1, active - mine

    def has_page(self, row: dict) -> bool:
        return row["status"] in self.page_statuses

    def paged(self) -> list[dict]:
        """The rows that get an asset page, in catalogue order."""
        return [row for row in self.rows if self.has_page(row)]

    def left_out_in_quarter(self, quarter: str | None) -> int:
        """How many assets added in `quarter` have a status in `share.excluded_statuses` (untracked): counted on their
        own, in no share (PRD K6)."""
        return self._left_out[("quarter", quarter)] if quarter else 0

    def left_out_like(self, asset_id: int) -> int:
        """How many assets of the asset's similarity group (same quarter, primary tag and chain group) are left out of
        the shares, so cannot be among its similar assets."""
        row = self.by_id[asset_id]
        return self._left_out[("group", *self._group(row))] if row["birth"] and row["quarter"] else 0

    @staticmethod
    def _group(row: dict) -> tuple:
        return (row["quarter"], row["tag"], row["chain"])

    def similar(self, asset_id: int) -> list[dict]:
        row = self.by_id[asset_id]
        if not row["birth"] or not row["quarter"]:
            return []
        members = self._peers.get(self._group(row), [])
        ordinal = _ordinal(row["birth"])
        start = bisect.bisect_left(members, (row["birth"], -1))
        left, right, picked = start - 1, start, []
        while len(picked) < self.count and (left >= 0 or right < len(members)):
            gap_left = ordinal - _ordinal(members[left][0]) if left >= 0 else None
            gap_right = _ordinal(members[right][0]) - ordinal if right < len(members) else None
            if gap_right is None or (gap_left is not None and gap_left <= gap_right):
                candidate, left = members[left], left - 1
            else:
                candidate, right = members[right], right + 1
            if candidate[1] != asset_id:
                picked.append(candidate)
        picked.sort()
        return [self.by_id[asset_id] for _, asset_id in picked]

    def shards(self) -> dict[str, list[list]]:
        """Search index rows by shard: an asset is listed under the first character of its symbol and of its name."""
        out: dict[str, list[list]] = {key: [] for key in shard_keys()}
        for row in self.rows:
            entry = [row["id"], row["symbol"], row["name"], row["status"], row["birth"] or "", row["chain"]]
            for key in {shard_key(text) for text in (row["symbol"], row["name"]) if text.strip()}:
                out[key].append(entry)
        return out


def _ordinal(day: str) -> int:
    return date.fromisoformat(day).toordinal()
