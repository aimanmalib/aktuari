# 0038 — Leaving the ranking within a year, by rank band and age

Status: accepted · 2026-12-08

## Context

The life table (ADR 0031) answers "how long do assets stay ranked" counted from the day they enter, and each asset
page gives the chance that an asset ranked as long as this one leaves within a year (ADR 0034). Neither uses where
the asset ranks. A reader looking at one asset today knows two things about it: its rank and how long it has been
ranked. The stored monthly rankings (ADR 0028, 164 snapshots 2013-05..2026-12) already hold both for every asset and
every month, so the question can be answered by rank band and age without any new API call.

## Decision

1. **Observation** (`aktuari/rank_hazard.py`, read from the `ranks` part of the life-table document): one asset in
   one monthly snapshot t in which it is ranked.
   - rank band = band of its rank at t, lower bounds in `rank_hazard.rank_bands` (1, 101, 501, 1001, 2501, 5001;
     the last band is open);
   - age = months since its first ranked month (t - first), lower bounds in `rank_hazard.age_bands_months`
     (0, 12, 24, 48);
   - assets ranked in the first snapshot are left out (their age is unknown), as in the life table.
2. **Event: left the ranking within the next `rank_hazard.window_months` (12) months.** The life table's exit rule
   (ADR 0031) applied to the snapshots t..t+12 only: the asset is missing from the last `exit_after_missing` (3) of
   them. Months missing in between are ignored, so an asset that dropped out and was back by month 12 did not leave.
   Nothing after t+12 is read, so the outcome is known on the day of snapshot t+12 and means the same thing in the
   walk-forward test as in hindsight. An observation is used only when snapshot t+12 exists.
3. **Rate and interval per cell** (rank band x age band): rate = events / observations. One asset is seen in many
   months of the same cell, so the observations are not independent. The 95% Wilson interval therefore uses
   n = the number of different assets in the cell, not the number of observations; this is wider than the
   per-observation interval (conservative). A cell with fewer than `rank_hazard.min_assets` (30) different assets
   gets no number.
4. **Walk-forward test** (the pattern of ADR 0035): for each calendar year Y, each cell's rate is forecast from
   the snapshots before the first day of Y only (observations whose t+12 is before Y). It is compared with the rate
   of the observations made in Y. A year is scored only when every outcome in it is known (t+12 within the data for
   December of Y); a cell is scored only when it has a number on both sides. Reported: how many (year, cell) rates
   fell below, inside or above the forecast's 95% interval.
5. **No page change in this step.** `python3 -m aktuari.rank_hazard <lifetable.json>` prints the table and the test
   as JSON; the asset-page sentence and the life-table section come later and read `rank_hazard.compute` and
   `rank_hazard.lookup`.

Considered and not taken: the exit rule over all later data (the life table's own "last ranked month"). It reads past
t+12: an asset out for months that came back years later is not an exit in hindsight but looked like one at the time,
so a walk-forward forecast would be judged against a different event from the one it could have seen.

## Measured (rankings 2013-05..2026-12, 0 API calls)

635,723 observations of 32,048 assets (t from 2013-06 to 2025-12), 181,223 of them followed by leaving within a year.
Rates fall with rank: in the first year after entering, 4.8% of observations ranked #1–#100 left within 12 months,
57.4% of those ranked #5001 and below. Walk-forward: 148 (year, cell) rates scored over 2015–2025; 20 fell inside the
forecast's band, 117 below it and 11 above it. As with the life table (ADR 0035), the rate from earlier years did not
hold for the next year; mostly fewer assets left than earlier years suggested. `docs/TEST-RESULTS.md`, "Rank-band
hazard".

## Consequences

- The table is fixed with the stored rankings (Startup plan, ADR 0031); it does not change with the daily snapshot.
- The age is time in the ranking, not the age of the project.
- The config check rejects band lists that do not start at rank 1 and month 0 or do not rise.

## Rollback

Nothing reads the module yet besides its tests. To remove it, delete `aktuari/rank_hazard.py`,
`tests/test_rank_hazard.py`, the `rank_hazard` block in `config/aktuari.json`, its four keys and the
`rank_hazard.config_errors` call in `aktuari/config.py`.
