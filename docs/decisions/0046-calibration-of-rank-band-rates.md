# 0046 — Showing how the rank-band rates held up (calibration chart)

Status: accepted · 2026-12-08

## Context

Each asset page leads with one rate: the share of assets at the same rank and age that left the ranking within 12
months (ADR 0038, ADR 0041). The walk-forward test of ADR 0038 already measures how far those rates can be trusted:
for every year, each cell's rate is worked out again from the rankings before that year began and compared with
what happened that year. Until now the page gave the result in one sentence under the rank-band table. A reader who
lands on an asset page could not see, in one look, how often the earlier rate matched later years.

## Decision

1. `/jadual-hayat/` gets the section `id="calibration"` ("How good is this number?") right after the rank-band
   table, built by `aktuari/lifetable_backtest.py` (`calibration`) and called at the end of
   `pages_rankbands.section`. No new computation: it reads `rank_hazard.backtest` from the same table the rank-band
   section uses (computed once per build).
2. The chart is a server-drawn SVG scatter: the rate from earlier years across, the share that left up, the same
   0..top scale on both axes (top = the next 10% step above the highest interval end or outcome), and a dashed
   diagonal labelled "as the earlier rate said". One dot per scored (year, rank band, age band). A dot inside the
   earlier rate's 95% interval is filled ink; a dot outside is a hollow ring, so the key never rests on colour alone.
   Each dot carries a `<title>` with year, band, age, earlier rate and interval, outcome and side.
3. Under the chart: the counts (inside, lower, higher) read from the test, a sentence that most rates came in lower
   only when more than half of them did, and a "Year by year" table (rates scored, lower, inside, higher) in a
   `<details>` element, which is also the text view of the chart.
4. The "Coins like this one" card links to the section on static asset pages and the client page; the compact card
   on the home hero leaves the link out, so the first screen measured for ADR 0043 does not change.

Measured on 2026-12-08 from the stored rankings (same numbers as ADR 0038): 148 yearly rates scored over 2015-2025;
20 inside the earlier rate's interval, 117 lower and 11 higher.

Considered and not taken: a bin-averaged reliability curve. With 148 points over very different cell sizes, bins
would hide which rates missed and by how much; one dot per rate shows all of them.

## Rollback

Remove `{lifetable_backtest.calibration(ctx)}` from the end of `pages_rankbands.section` and the two
`calibration_link` calls in `aktuari/site/likethis.py`, then rebuild. To remove the feature, also delete the
calibration functions in `aktuari/lifetable_backtest.py`, the `cal` locale keys, the `.calib` rules in `life.css`
and `tests/test_site_calibration.py`.
