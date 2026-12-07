# 0035 — Walk-forward test of the life table

Status: accepted · 2026-12-07

## Context

The life table (ADR 0031) says, per entry year, how many of every 1,000 assets were still ranked at each age, with a
95% band. A reader will use those numbers as a base rate for the next coin: "about 400 of 1,000 are still ranked two
years later". Nothing on the page said whether such a rate, taken from earlier years, would have held for the year
that came next. The band only says how precisely the earlier rate is measured.

## Decision

1. **One test, from the stored rankings only** (`aktuari/lifetable_backtest.py`, no API call). For every entry year Y,
   the forecast of the share still ranked `life_table.backtest.months` (24) after entering is made from what could
   be seen on the first day of Y:
   - only the assets that entered before Y (and after the first snapshot, as in ADR 0031);
   - each one watched up to the last snapshot before Y: months at or after the cut are dropped before the fit, so an
     asset that looked gone then (missing from the last `exit_after_missing` snapshots before the cut) is counted as
     gone even if it came back later;
   - the same Kaplan–Meier fit and Greenwood log-log 95% band as the rest of the life table.
2. **Scored years**: at least `life_table.min_cohort` assets, every asset's outcome at the age known (none censored
   before it), and at least `life_table.min_at_risk` earlier assets still watched at the age on the cut.
3. **Compared with what happened**: the share of Y still ranked past the age (equal to the life table's own S(24)
   for Y, since no asset is censored before it), and whether it falls below, inside or above the forecast's band.
4. **Brier score per asset** over all scored years, for three rates: the walk-forward forecast; today's overall rate
   at the age (uses the future; the number the page leads with); each year's own rate (known only afterwards; the
   lowest score any single rate per year can reach). A chance of one in two for every asset scores 0.25.
5. **Page**: section `id="walk-forward"` on `/jadual-hayat/`, English and Malay, one table and one plain sentence
   chosen from the numbers (worse or better than today's overall rate). Shown whenever the life table is.
6. **Tests**: a leak test (changing every month at or after the cut, and the year itself, leaves the forecast
   unchanged; it fails when the fit watches to the end of the data), an exit seen only later, unscored years, and
   hand-computed Brier scores.

## Measured (rankings 2013-05..2026-12)

Nine entry years scored, 2016–2024, 27,191 assets. The share still ranked two years later fell outside the forecast's
band in all nine: lower than forecast six times, higher three times; every forecast from 2020 on was too high (2022:
forecast 667 of 1,000, 321 happened). Brier: walk-forward 0.2778, today's overall rate 0.2372, each year's own rate
0.2206. The rate from earlier years did not hold. `docs/TEST-RESULTS.md`, "Walk-forward".

## Consequences

- The page now says in plain words that the life table describes the past and is not a forecast for the next year.
- The test reads the `ranks` part of the life-table document (ADR 0034); a document without it shows no section.
- The data is fixed (Startup plan, ADR 0031), so the numbers do not change with the daily snapshot.

## Rollback

Remove `{lifetable_backtest.section(ctx)}` and the import from `aktuari/site/pages_lifetable.py` and rebuild: the
section goes, nothing else reads the module. To remove it fully, also delete `aktuari/lifetable_backtest.py`,
`tests/test_lifetable_backtest.py`, the `life_table.backtest` config block and its key in `aktuari/config.py`, and the
`life.wf_*` keys in both locale files.
