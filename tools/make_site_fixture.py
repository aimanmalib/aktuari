"""Write the offline site fixture: a model built from a seeded synthetic catalogue, never from CoinMarketCap rows.

The site shows a "sample build" notice whenever the model's source is synthetic. The receipts listed on /resit are the
real keyless calls this project made (tests/fixtures/keyless/receipts.json); none of them fed the synthetic numbers.

    python tools/make_site_fixture.py            # writes config paths.fixture_model and paths.fixture_catalogue
    python tools/make_site_fixture.py --check    # exit 1 if a committed fixture differs from a fresh build
"""

from __future__ import annotations

import argparse
import copy
import json
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aktuari import catalogue, config, model  # noqa: E402

SEED = 20261122
ASSETS = 5000
SNAPSHOT = "2026-11-22T00:00:00Z"
FIRST_BIRTH = datetime(2014, 1, 1, tzinfo=UTC)
# Weibull lifetimes with shape < 1: most failures come early, as in a catalogue of new listings.
SHAPE = 0.7
SCALE_DAYS = 1500
UNTRACKED_SHARE = 0.08
NO_BIRTH_SHARE = 0.02
# Neutral group names: the sample build must not read as a claim about any real tag or chain.
# (tag slug, share of assets, lifetime scale multiplier); assets past the last share have no tag.
TAGS = (
    ("sample-tag-a", 0.22, 0.45),
    ("sample-tag-b", 0.18, 1.6),
    ("sample-tag-c", 0.12, 1.0),
    ("sample-tag-d", 0.03, 1.0),
)
# (platform slug, share of assets, lifetime scale multiplier); the rest are native coins.
CHAINS = (("sample-chain-1", 0.36, 0.7), ("sample-chain-2", 0.14, 1.2), ("sample-chain-3", 0.04, 1.0))
TOP = 100
HISTORY_FIRST_YEAR = 2014
# Symbols: a first character spread over every search shard, then a digit, so they do not read as real tickers.
# One symbol is shared by several assets, as many real symbols are, to show how the search tells them apart.
FIRST_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789$"
SYMBOL_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
SHARED_SYMBOL = "SAMPLE"
SHARED_COUNT = 12


def _pick(rng: random.Random, table: tuple) -> tuple[str | None, float]:
    roll, edge = rng.random(), 0.0
    for key, share, scale in table:
        edge += share
        if roll < edge:
            return key, scale
    return None, 1.0


def synthetic_assets(seed: int = SEED, count: int = ASSETS) -> list[dict]:
    rng = random.Random(seed)  # noqa: S311 - reproducible test data, not security
    snapshot = model.parse_moment(SNAPSHOT)
    span = (snapshot - FIRST_BIRTH).days
    assets = []
    for i in range(count):
        # Births skew recent: the catalogue grows each year.
        birth = FIRST_BIRTH + timedelta(days=int(span * rng.random() ** 0.6))
        tag, tag_scale = _pick(rng, TAGS)
        chain, chain_scale = _pick(rng, CHAINS)
        end = birth + timedelta(days=int(rng.weibullvariate(SCALE_DAYS * tag_scale * chain_scale, SHAPE)))
        roll = rng.random()
        if roll < UNTRACKED_SHARE:
            status = "untracked"
        elif end < snapshot:
            status = "inactive"
        else:
            status = "active"
        no_birth = rng.random() < NO_BIRTH_SHARE
        assets.append(
            {
                "id": i + 1,
                "status": status,
                "birth": None if no_birth else birth.date().isoformat(),
                "birth_source": "synthetic",
                "added": None if no_birth else birth.date().isoformat(),
                "last": end.date().isoformat() if status == "inactive" else None,
                "end": end.date().isoformat(),
                "tags": [tag] if tag else [],
                "platform": {"slug": chain, "name": chain.replace("-", " ").capitalize()} if chain else None,
            }
        )
    return assets


def label(assets: list[dict], seed: int = SEED) -> None:
    """Give each synthetic asset a neutral symbol and name (a separate stream: the model numbers do not change)."""
    rng = random.Random(seed + 2)  # noqa: S311 - reproducible test data, not security
    shared = set(rng.sample(range(len(assets)), SHARED_COUNT))
    for i, asset in enumerate(assets):
        if i in shared:
            symbol = SHARED_SYMBOL
        else:
            tail = "".join(rng.choice(SYMBOL_CHARS) for _ in range(rng.randint(1, 2)))
            symbol = f"{rng.choice(FIRST_CHARS)}{rng.randint(0, 9)}{tail}"
        asset["symbol"] = symbol
        asset["name"] = f"{symbol.lstrip('$')} sample {asset['id']}"


def history(assets: list[dict], seed: int = SEED) -> tuple[list[dict], dict]:
    """Synthetic top-100 snapshots on the configured days of each year, and today's status and rank of each asset."""
    rng = random.Random(seed + 1)  # noqa: S311 - reproducible test data, not security
    cfg = config.load()
    days = config.get(cfg, "api.listings_historical.month_days")
    snapshot = model.parse_moment(SNAPSHOT)
    snapshots = []
    for year in range(HISTORY_FIRST_YEAR, snapshot.year + 1):
        for day in days:
            date = model.parse_moment(f"{year}-{day}")
            if date > snapshot:
                continue
            alive = [
                a["id"]
                for a in assets
                if a["birth"] and model.parse_moment(a["birth"]) <= date < model.parse_moment(a["end"])
            ]
            # Older assets are more likely to rank high: sort by a noisy age.
            alive.sort(key=lambda i: assets[i - 1]["birth"] + str(rng.random())[:4])
            if alive:
                snapshots.append({"date": date.date().isoformat(), "ids": alive[:TOP]})
    active = [a["id"] for a in assets if a["status"] == "active"]
    active.sort(key=lambda i: (assets[i - 1]["birth"] or "9999") + str(rng.random())[:3])
    rank = {asset_id: position + 1 for position, asset_id in enumerate(active)}
    current = {a["id"]: {"status": a["status"], "rank": rank.get(a["id"])} for a in assets}
    return snapshots, current


def keyless_receipts(cfg: dict) -> list[dict]:
    path = config.ROOT / config.get(cfg, "fixtures.keyless_dir") / "receipts.json"
    return json.loads(path.read_text(encoding="utf-8"))


def unfrozen(cfg: dict) -> dict:
    """The config with the tag and chain groups ranked from the synthetic assets, not the frozen real lists, so the
    fixture does not change when the real groups are frozen or refrozen."""
    cfg = copy.deepcopy(cfg)
    for name in ("tags", "chains"):
        cfg["groups"][name].update(frozen=False, list=[])
    return cfg


def build_catalogue(cfg: dict) -> dict:
    cfg = unfrozen(cfg)
    assets = synthetic_assets()
    label(assets)
    return catalogue.build(assets, cfg, snapshot_at=SNAPSHOT, source_kind="synthetic", parse=model.parse_moment)


def build(cfg: dict) -> dict:
    cfg = unfrozen(cfg)
    # The synthetic history spans every configured year: no API plan limits it.
    cfg["api"]["listings_historical"]["plan_history_months"] = None
    assets = synthetic_assets()
    label(assets)  # symbols for the symbols section; a separate random stream, so no other number changes
    snapshots, current = history(assets)
    return model.build(
        assets,
        keyless_receipts(cfg),
        cfg,
        snapshot_at=SNAPSHOT,
        source_kind="synthetic",
        history=snapshots,
        current=current,
    )


def render(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with the committed fixture instead of writing")
    args = parser.parse_args(argv)
    cfg = config.load()
    outputs = {"paths.fixture_model": build, "paths.fixture_catalogue": build_catalogue}
    status = 0
    for key, make in outputs.items():
        target = config.ROOT / config.get(cfg, key)
        text = render(make(cfg))
        if args.check:
            same = target.exists() and target.read_text(encoding="utf-8") == text
            print(f"site fixture: {'OK' if same else 'DIFFERS'} ({target.relative_to(config.ROOT)})")
            status |= 0 if same else 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"site fixture: wrote {target.relative_to(config.ROOT)} ({len(text)} bytes)")
    return status


if __name__ == "__main__":
    sys.exit(main())
