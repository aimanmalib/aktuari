"""Freeze the tag and chain groups (PRD K7) from the latest stored snapshot into config/aktuari.json.

Until frozen, the groups are ranked from whatever snapshot is computed, so they could change from one day to the next.
This ranks them once with the rule in config (`groups.tags.*`, `groups.chains.*`; assets dated by `share.birth_field`)
and writes `list` and `frozen: true` for both. Only those two lines per group change in the file; the result is read
back and compared before it replaces the file. A frozen config is left alone.

    python tools/freeze_groups.py [--config config/aktuari.json] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from aktuari import cohorts, config, model, share, snapshot  # noqa: E402
from aktuari.store import Store  # noqa: E402


class FreezeError(RuntimeError):
    pass


def ranked(assets: list[dict], cfg: dict) -> tuple[list[str], list[dict]]:
    dated = share.dated(assets)
    return cohorts.rank_tags(dated, cfg, model.parse_moment), cohorts.rank_chains(dated, cfg)


def _set_block(text: str, name: str, items: list) -> str:
    """Replace `"frozen": false` and `"list": []` inside the `"<name>": {` block of the groups section."""
    block = re.compile(rf'("{name}": \{{[^{{}}]*?)"frozen": false,(\s*)"list": \[\]', re.S)
    value = json.dumps(items, ensure_ascii=False)
    text, count = block.subn(lambda m: f'{m.group(1)}"frozen": true,{m.group(2)}"list": {value}', text)
    if count != 1:
        raise FreezeError(f"groups.{name}: expected one unfrozen block with an empty list, found {count}")
    return text


def freeze(text: str, tags: list[str], chains: list[dict]) -> str:
    """The config text with both groups frozen; refuses when the edit does not give exactly the expected config."""
    before = json.loads(text)
    after_text = _set_block(_set_block(text, "tags", tags), "chains", chains)
    expected = json.loads(text)
    expected["groups"]["tags"].update(frozen=True, list=tags)
    expected["groups"]["chains"].update(frozen=True, list=chains)
    if json.loads(after_text) != expected or before == expected:
        raise FreezeError("the edited config is not the expected one; nothing written")
    return after_text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, default=config.ROOT / "config" / "aktuari.json")
    parser.add_argument("--dry-run", action="store_true", help="print the lists, do not write")
    args = parser.parse_args(argv)
    cfg = config.load(args.config)
    if config.get(cfg, "groups.tags.frozen") or config.get(cfg, "groups.chains.frozen"):
        print("freeze_groups: already frozen, nothing to do")
        return 0
    root = config.ROOT
    store = Store(root / config.get(cfg, "paths.database"), root / config.get(cfg, "paths.raw_dir"))
    snap = snapshot.read(store, cfg)
    if snap is None or snap.incomplete:
        print("freeze_groups: no complete snapshot in the store (run `aktuari ambil` first)", file=sys.stderr)
        return 1
    tags, chains = ranked(snap.assets, cfg)
    print(json.dumps({"snapshot_at": snap.snapshot_at, "tags": tags, "chains": chains}, ensure_ascii=False, indent=2))
    if args.dry_run:
        return 0
    try:
        text = freeze(args.config.read_text("utf-8"), tags, chains)
    except FreezeError as exc:
        print(f"freeze_groups: {exc}", file=sys.stderr)
        return 1
    temporary = args.config.with_name(f".{args.config.name}.tmp")
    temporary.write_text(text, "utf-8")
    os.replace(temporary, args.config)
    print(f"freeze_groups: wrote {args.config.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
