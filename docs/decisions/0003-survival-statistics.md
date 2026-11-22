# 0003 — Survival statistics on the standard library

Status: accepted · 2026-11-22

## Context

Aktuari's curves, medians and group comparisons (PRD K9) must be right to within 1e-6 of an established
implementation (PRD H2), while the product keeps `dependencies = []` (ADR 0001). The calculations are small: at most
tens of thousands of assets, one pass per curve.

## Decision

- **`aktuari/stats/km.py`**: Kaplan–Meier with the Greenwood variance and the log-log ("exponential Greenwood") 95 %
  band, the same conventions as `lifelines`: the timeline is 0 plus every distinct observed time; at a tied time
  events come before censorings; the band is `[1, 1]` where S = 1 and `[0, 0]` where S = 0. A quantile time (the
  median) is the first timeline point at or below the quantile, and its interval applies the same rule to the two
  band edges. `KMCurve.at(t)` reads the step function at a horizon (12/24/36 months, `definitions.horizons_months`).
- **`aktuari/stats/logrank.py`**: log-rank for two or more groups (`Z' V^-1 Z` over k - 1 groups, solved by Gaussian
  elimination), p from the chi-squared tail, computed as the regularised upper incomplete gamma function (series below
  `a + 1`, Lentz continued fraction above). The z value comes from `statistics.NormalDist`.
- **Reference fixture**: `tools/make_km_reference.py` ran once in a throwaway virtual environment with
  `lifelines` 0.30.3 (numpy 2.5.5, pandas 2.3.3), which was then deleted; `tests/fixtures/km_reference.json` keeps
  the inputs and the results. Three seeded synthetic sets (ties, observations at time 0, heavy censoring, a curve that
  reaches 0, 2- and 4-group log-rank) and one set of real values from the keyless fixture (days from `date_launched`
  to `date_added` for PEPE-symbol assets: a numeric check, not a mortality result). A test rebuilds the inputs from
  the generator and checks them against the stored ones.
- Units are the caller's: the functions take plain numbers. Cohort code (K6/K7) decides that durations are months.

## Consequences

The keyless fixture holds no death times for inactive assets (TEST-RESULTS, keyless section), so no real mortality
curve is in the reference set; the first one comes from the keyed snapshot (PELAN K1). Measured differences are in
`docs/TEST-RESULTS.md` (H2).

## Rollback

Nothing outside `tests/` calls `aktuari.stats` yet. Revert the commit that added `aktuari/stats/`, the two
`tests/test_stats_*.py` files, the fixture and the tool. A later switch to another reference version means rerunning
the tool in a fresh environment and reviewing the diff of the fixture.
