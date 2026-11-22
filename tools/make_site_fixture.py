"""Write the offline site fixture: a model built from a seeded synthetic catalogue, never from CoinMarketCap rows.

The site shows a "sample build" notice whenever the model's source is synthetic. The receipts listed on /resit are the
real keyless calls this project made (tests/fixtures/keyless/receipts.json); none of them fed the synthetic numbers.

    python tools/make_site_fixture.py            # writes the path in config paths.fixture_model
    python tools/make_site_fixture.py --check    # exit 1 if the committed fixture differs from a fresh build
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from aktuari import config, model  # noqa: E402

SEED = 20261122
ASSETS = 1500
SNAPSHOT = "2026-11-22T00:00:00Z"
FIRST_BIRTH = datetime(2014, 1, 1, tzinfo=UTC)
# Weibull lifetimes with shape < 1: most failures come early, as in a catalogue of new listings.
SHAPE = 0.7
SCALE_DAYS = 1500
UNTRACKED_SHARE = 0.08
NO_BIRTH_SHARE = 0.02


def synthetic_assets(seed: int = SEED, count: int = ASSETS) -> list[dict]:
    rng = random.Random(seed)  # noqa: S311 - reproducible test data, not security
    snapshot = model.parse_moment(SNAPSHOT)
    span = (snapshot - FIRST_BIRTH).days
    assets = []
    for i in range(count):
        # Births skew recent: the catalogue grows each year.
        birth = FIRST_BIRTH + timedelta(days=int(span * rng.random() ** 0.6))
        end = birth + timedelta(days=int(rng.weibullvariate(SCALE_DAYS, SHAPE)))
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
                "last": end.date().isoformat() if status == "inactive" else None,
            }
        )
    return assets


def keyless_receipts(cfg: dict) -> list[dict]:
    path = config.ROOT / config.get(cfg, "fixtures.keyless_dir") / "receipts.json"
    return json.loads(path.read_text(encoding="utf-8"))


def build(cfg: dict) -> dict:
    return model.build(synthetic_assets(), keyless_receipts(cfg), cfg, snapshot_at=SNAPSHOT, source_kind="synthetic")


def render(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with the committed fixture instead of writing")
    args = parser.parse_args(argv)
    cfg = config.load()
    target = config.ROOT / config.get(cfg, "paths.fixture_model")
    text = render(build(cfg))
    if args.check:
        same = target.exists() and target.read_text(encoding="utf-8") == text
        print(f"site fixture: {'OK' if same else 'DIFFERS'} ({target.relative_to(config.ROOT)})")
        return 0 if same else 1
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(f"site fixture: wrote {target.relative_to(config.ROOT)} ({len(text)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
