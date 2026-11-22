"""Write tests/fixtures/km_reference.json: input data sets plus the reference implementation's results (PRD H2).

The reference is the `lifelines` package. It is never a dependency of Aktuari: run this once in a throwaway virtual
environment, commit the JSON, delete the environment. Tests then compare Aktuari's own code to the stored numbers.

    work=$(mktemp -d)
    uv venv --quiet --python 3.12 "$work/venv"
    uv pip install --quiet --python "$work/venv" lifelines==0.30.3
    "$work/venv/bin/python" -I tools/make_km_reference.py --out tests/fixtures/km_reference.json
    rm -rf "$work"

The data sets are generated here with a fixed seed (so the inputs can be rebuilt without lifelines, `--inputs-only`)
and one comes from the committed keyless fixture. Inputs are stored in the JSON, so tests never rerun this script.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PEPE_FIXTURE = ROOT / "tests" / "fixtures" / "keyless" / "info_pepe.json"
SEED = 20261122
CONFIDENCE = 0.95
HORIZONS = [12, 24, 36]


def _censor(rng: random.Random, event_time: float, censor_time: float, digits: int) -> tuple[float, int]:
    t = min(event_time, censor_time)
    return round(t, digits), int(event_time <= censor_time)


def synthetic_sets() -> list[dict]:
    rng = random.Random(SEED)  # noqa: S311 - reproducible test data, not security
    sets = []

    # Two groups with different hazards, durations rounded to 0.1 so ties between events and censorings occur.
    rows = []
    for group, mean in (("a", 18.0), ("b", 30.0)):
        for _ in range(150):
            rows.append((group, *_censor(rng, rng.expovariate(1 / mean), rng.uniform(0, 60), 1)))
    sets.append(
        _dataset(
            "exponential_two_groups",
            "Exponential lifetimes (means 18 and 30), uniform censoring 0-60, rounded to 0.1.",
            rows,
        )
    )

    # Four groups, heavy censoring, whole numbers (many ties, some at time 0).
    rows = []
    for group, scale in (("g1", 14.0), ("g2", 22.0), ("g3", 30.0), ("g4", 45.0)):
        for _ in range(125):
            dropout = rng.expovariate(1 / 40) if rng.random() < 0.5 else 48.0
            rows.append((group, *_censor(rng, rng.weibullvariate(scale, 0.7), min(dropout, 48.0), 0)))
    sets.append(
        _dataset(
            "weibull_four_groups",
            "Weibull lifetimes (shape 0.7, four scales), administrative censoring "
            "at 48 plus random dropout, rounded to whole units.",
            rows,
        )
    )

    # Small set whose last observation is an event, so the curve reaches 0.
    rows = [("x", *_censor(rng, rng.uniform(1, 40), rng.uniform(5, 60), 0)) for _ in range(24)]
    rows.append(("x", 61.0, 1))
    sets.append(_dataset("small_ends_in_event", "25 subjects, the longest one has the event: S reaches 0.", rows))
    return sets


def keyless_set() -> dict:
    """Days from `date_launched` to `date_added` for the PEPE-symbol assets in the keyless fixture (all observed).

    A numeric check on real values from the API, not a mortality result. Assets without `date_launched`, or added
    before their stated launch, are left out.
    """
    data = json.loads(PEPE_FIXTURE.read_text())["data"]["PEPE"]
    rows = []
    for asset in sorted(data, key=lambda a: a["id"]):
        if not asset.get("date_launched"):
            continue
        added = datetime.fromisoformat(asset["date_added"].replace("Z", "+00:00"))
        launched = datetime.fromisoformat(asset["date_launched"].replace("Z", "+00:00"))
        days = (added - launched).total_seconds() / 86400
        if days >= 0:
            rows.append(("pepe", round(days, 4), 1))
    return _dataset(
        "keyless_pepe_listing_lag",
        "Days from date_launched to date_added, PEPE-symbol assets in "
        "tests/fixtures/keyless/info_pepe.json; all observed.",
        rows,
    )


def _dataset(name: str, description: str, rows: list[tuple[str, float, int]]) -> dict:
    return {
        "name": name,
        "description": description,
        "groups": [r[0] for r in rows],
        "durations": [float(r[1]) for r in rows],
        "events": [r[2] for r in rows],
    }


def _num(x: float) -> float | None:
    x = float(x)
    return None if math.isnan(x) else (x if math.isfinite(x) else None)


def reference(dataset: dict) -> dict:
    import pandas as pd
    from lifelines import KaplanMeierFitter
    from lifelines.statistics import multivariate_logrank_test
    from lifelines.utils import median_survival_times

    kmf = KaplanMeierFitter(alpha=1 - CONFIDENCE)
    kmf.fit(dataset["durations"], event_observed=dataset["events"])
    sf = kmf.survival_function_.iloc[:, 0]
    ci = kmf.confidence_interval_
    lower_col = [c for c in ci.columns if "lower" in c][0]
    upper_col = [c for c in ci.columns if "upper" in c][0]
    med_ci = median_survival_times(ci)
    horizons = []
    for t in HORIZONS:
        row = ci.loc[:t].iloc[-1]
        horizons.append(
            {
                "t": t,
                "survival": _num(kmf.survival_function_at_times(t).iloc[0]),
                "lower": _num(row[lower_col]),
                "upper": _num(row[upper_col]),
            }
        )
    out = {
        "times": [float(t) for t in sf.index],
        "survival": [_num(v) for v in sf.values],
        "lower": [_num(v) for v in ci[lower_col].values],
        "upper": [_num(v) for v in ci[upper_col].values],
        "median": _num(kmf.median_survival_time_),
        "median_lower": _num(med_ci[lower_col].iloc[0]),
        "median_upper": _num(med_ci[upper_col].iloc[0]),
        "horizons": horizons,
    }
    if len(set(dataset["groups"])) > 1:
        result = multivariate_logrank_test(
            pd.Series(dataset["durations"]), pd.Series(dataset["groups"]), pd.Series(dataset["events"])
        )
        out["logrank"] = {
            "statistic": float(result.test_statistic),
            "p_value": float(result.p_value),
            "df": int(result.degrees_of_freedom),
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / "tests" / "fixtures" / "km_reference.json"))
    parser.add_argument("--inputs-only", action="store_true", help="print the data sets without lifelines")
    args = parser.parse_args(argv)
    sets = [*synthetic_sets(), keyless_set()]
    if args.inputs_only:
        print(json.dumps(sets))
        return 0
    import lifelines
    import numpy
    import pandas

    doc = {
        "about": "Reference Kaplan-Meier and log-rank results for PRD H2, generated by tools/make_km_reference.py.",
        "reference": {"lifelines": lifelines.__version__, "numpy": numpy.__version__, "pandas": pandas.__version__},
        "confidence": CONFIDENCE,
        "seed": SEED,
        "datasets": [{**d, "reference": reference(d)} for d in sets],
    }
    Path(args.out).write_text(json.dumps(doc, indent=1) + "\n")
    print(f"wrote {args.out}: {len(sets)} data sets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
