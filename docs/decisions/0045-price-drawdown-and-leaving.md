# 0045 — Price drawdown and leaving the ranking within a year

Status: accepted · 2026-12-08

## Context

The rank-band table (ADR 0038, ADR 0039) gives the chance that an asset of a given rank and age leaves the monthly
ranking within 12 months. It has no price dimension: a reader looking at a coin that has fallen far from its high
cannot see whether such coins leave more often. The stored monthly bodies of `listings/historical` (ADR 0028) carry
each ranked asset's USD price on the snapshot day, so the question can be answered from data already fetched, with
no new API call (ADR 0012).

## Decision

1. `aktuari/drawdown.py` reads the USD price of every ranked row from the stored bodies, inside `kira` on the host.
   For an asset in month t, the drawdown = 1 - price(t) / its highest price in its ranked months up to and including
   t. Nothing after t is read (a test fails when the peak includes a later month). An observation needs a price above
   zero at t and in at least `drawdown.min_prior_months` (1) earlier ranked months.
2. The observations, the outcome (left within `rank_hazard.window_months` by the life table's exit rule), the rank
   bands and the cell statistics (95% Wilson interval on the number of different assets; no number below
   `rank_hazard.min_assets`) are those of `aktuari.rank_hazard` - no second definition. Drawdown bands =
   `drawdown.bands_percent` lower bounds: less than 50%, 50-89%, 90% or more.
3. Only counts are written to the life-table document, in a `drawdown` part: per cell (rank band x drawdown band) and
   per drawdown band over every rank, plus the drawdown band (one of three, no price) of each asset ranked in the
   latest snapshot. No price is published (PRD section 3). The part is reused while the stored bodies and the
   settings are the same.
4. `/jadual-hayat/` gets the section `id="drawdown"` after the rank-band table: one sentence over every rank, one
   sentence counting the rank bands where the deepest drawdown left more often, less often, or with overlapping
   intervals, and the table. The "Coins like this one" card on a static asset page gets one sentence with the
   asset's drawdown band and its cell; the home hero (compact card) and the client page leave it out.

Measured on 2026-12-08 from the stored rankings (164 monthly snapshots, 602,622 asset-months): over every rank,
assets 90% or more below their earlier monthly high left within 12 months at 30.5% (29.9-31.2%), against 24.8%
(24.2-25.4%) for those less than 50% below. Inside one rank band the gap is not steady: of 6 rank bands, the deepest
drawdown band's interval lies above the shallowest band's in 2 (#1,001-#2,500 and #2,501-#5,000), below it in 2
(#501-#1,000 and #5,001 or lower), and overlaps it in 2 (the top 100: 0.8% against 2.2%; #101-#500).

## Rollback

Remove the `{pages_rankbands.drawdown(ctx)}` call in `aktuari/site/pages_lifetable.py` and the `drawdown_line` call
in `aktuari/site/likethis.py`, then rebuild; nothing else reads the part. To remove the feature, also delete
`aktuari/drawdown.py`, the drawdown lines in `aktuari/compute.py`, the drawdown functions in
`aktuari/site/pages_rankbands.py`, the `drawdown` config block (and its check in `aktuari/config.py`), the `dd`
locale keys, `.dd-table` in `life.css`, the price walk in `tools/make_life_fixture.py` and `tests/test_drawdown.py`.
