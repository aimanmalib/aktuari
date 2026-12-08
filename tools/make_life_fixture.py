"""Write the offline life-table fixture (ADR 0031): spells drawn from a seed for the synthetic site catalogue, never
from CoinMarketCap rows, then summarised by the same `aktuari.lifetable.build` the real table uses. The prices of the
drawdown part (ADR 0045) are a seeded random walk too.

    python tools/make_life_fixture.py            # writes config paths.fixture_life_table
    python tools/make_life_fixture.py --check    # exit 1 if the committed fixture differs from a fresh build
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aktuari import config, drawdown, lifetable, rank_history, rankings  # noqa: E402

SEED = 20261206
RANKED = 0.85  # share of catalogue assets given a spell
RANKS_EVERY = 4  # one spell in RANKS_EVERY gets a monthly rank series (ADR 0034), to keep the fixture small


def spells(catalogue: dict, months: int, rng: random.Random) -> list[lifetable.Spell]:
    """One spell for most assets: entry weighted towards recent months, a geometric time ranked (median ~ 18)."""
    at_id = catalogue["fields"].index("id")
    out = []
    for row in sorted(catalogue["rows"], key=lambda r: r[at_id]):
        if rng.random() > RANKED:
            continue
        first = min(months - 1, int(months * rng.random() ** 0.45))
        length = 1
        while rng.random() < 0.962 and first + length < months:
            length += 1
        gap = 7 if rng.random() < 0.03 else 0
        out.append(lifetable.Spell(row[at_id], first, first + length - 1, max(1, length - gap), gap))
    return out


def make(cfg: dict) -> dict:
    catalogue = json.loads((ROOT / config.get(cfg, "paths.fixture_catalogue")).read_text("utf-8"))
    dates = rankings.month_dates(cfg)
    rng = random.Random(SEED)  # noqa: S311 - reproducible test data, not security
    spell_list = spells(catalogue, len(dates), rng)
    document = lifetable.build(spell_list, dates, catalogue, cfg, source=[])
    document["ranks"] = rank_history.part(rank_rows(spell_list, rng))
    prices = price_walks(document["ranks"]["rows"], random.Random(SEED + 1))  # noqa: S311 - test data
    document["drawdown"] = drawdown.table(document, prices, cfg)  # counts only, as the real part (ADR 0045)
    return document


def price_walks(rows: list[list], rng: random.Random) -> dict[int, dict[int, float]]:
    """A synthetic USD price (log random walk with a downward drift) in every ranked month of each rank row."""
    out = {}
    for asset_id, first, series in rows:
        level, prices = rng.uniform(-3, 2), {}
        for i, rank in enumerate(series):
            level += rng.gauss(-0.03, 0.25)
            if rank:
                prices[first + i] = 10**level
        out[asset_id] = prices
    return out


def rank_rows(spell_list: list[lifetable.Spell], rng: random.Random) -> list[list]:
    """A random-walk rank (log scale) for every RANKS_EVERY-th spell, 0 in the months of its gap."""
    out = []
    for spell in spell_list[::RANKS_EVERY]:
        level = rng.uniform(1.5, 3.6)  # log10 of the starting rank
        series = []
        for _ in range(spell.last - spell.first + 1):
            level = min(4.0, max(0.0, level + rng.gauss(0.02, 0.12)))
            series.append(max(1, round(10**level)))
        if spell.gap:
            start = len(series) // 2 - spell.gap // 2
            for i in range(max(1, start), min(len(series) - 1, start + spell.gap)):
                series[i] = 0
        out.append([spell.asset_id, spell.first, series])
    return out


def text(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    cfg = config.load()
    target = ROOT / config.get(cfg, "paths.fixture_life_table")
    fresh = text(make(cfg))
    if args.check:
        same = target.exists() and target.read_text("utf-8") == fresh
        print(f"make_life_fixture: {'OK' if same else 'DIFFERS'} {target.relative_to(ROOT)}")
        return 0 if same else 1
    target.write_text(fresh, "utf-8")
    print(f"make_life_fixture: wrote {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
