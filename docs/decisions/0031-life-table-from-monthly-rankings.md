# 0031 — Life table from the monthly rankings

Status: accepted · 2026-12-06

Supersedes in part: ADR 0004 (no inactive dates, so an inactive share instead of a lifetime) — the share stays; the
"no lifetime to draw" part no longer holds.

## Context

The PRD asked for a Kaplan–Meier life table of coins (K6, K9, K10). ADR 0004 replaced it with the inactive share,
because the map endpoint gives no date for when an asset became inactive. ADR 0028 then fetched
`/v1/cryptocurrency/listings/historical` on the first day of every month from 2013-05 to 2026-12 at full depth
(164 dates, 243 pages, 736,800 rows, every answer with a receipt). Those snapshots say, for every asset, in which
months it was in CoinMarketCap's ranking. That is enough for a life table of time ranked, which is a different
quantity from time active, and is named that way everywhere.

## Decision

1. **Definitions, in config `life_table` and printed on `/kaedah/`:**
   - ranked in month m = the asset's id is in the snapshot for the first day of m;
   - entry = the first ranked month;
   - exit = the month after the last ranked month, counted only when the asset is missing from the last
     `exit_after_missing` (3) snapshots; otherwise it is still ranked and censored at the last snapshot;
   - months missing in between are ignored; assets with a gap of at least `gap_report_months` (6) are counted;
   - assets in the first snapshot (2013-05) entered on or before it and are left out of the curves
     (`exclude_first_snapshot`), counted.
2. **Statistics** use the existing `aktuari.stats` code (ADR 0003): Kaplan–Meier, Greenwood log-log 95% bands,
   medians with intervals, log-rank. Published per 1,000 at 1, 2, 3, 5 and 8 years, overall and per entry year with
   at least `min_cohort` (100) assets; an age is shown only while `min_at_risk` (10) assets can still be watched.
3. **Chains within one entry year** (`aktuari.lifetable_compare`): pairs of chain groups (the asset's chain today;
   "other" and derivatives are mixtures and are not compared), both with at least `compare.min_n` (500) assets and
   old enough to be watched for `compare.months` (24). A finding needs log-rank p < 0.05, non-overlapping 95%
   intervals at 24 months and a gap of at least 10 points (PRD K9). Every tested pair is published.
4. **Status today against ever ranked**: for each listing status, how many assets were in a monthly ranking at
   least once.
5. **Output**: `aktuari kira` writes `data/lifetable.json` (`paths.life_table`). Each asset's spell is kept in it with
   the SHA-256 of every body it was read from, so an unchanged rankings store is not parsed again. The life table
   never stops `kira`: without the rankings store the census is still written.
6. **Pages, behind `life_table.enabled`**: `/jadual-hayat/` (headline, chart, table per entry year, ever ranked by
   status, chains, exits by age), one line on every asset page (static and client, through a life index
   `/indeks/hayat/<bucket>.json`), the method definitions, and the home H1 when the overall median can be estimated.
7. **Recount**: `tools/recompute_lifetable.py` reads the same bodies straight from SQLite and gzip, checks each
   SHA-256, and counts again with its own code.

## Consequences

- The rankings cannot be fetched again on the Basic plan (twelve months back), so the life table is a fixed table
  from the event's Startup plan; it is not refreshed with the daily snapshot. The pages say so.
- Leaving the ranking is not the end of a project; pages use "ranked", "still ranked" and "left the ranking".
- The chain group is today's, so an asset that moved chain is counted under its current chain.

## Rollback

Set `life_table.enabled` to `false` in `config/aktuari.json` and rebuild: the page, the asset lines, the method
definitions and the home H1 go back to the census, and the method page prints the "not built" paragraph again. To
remove the feature, also delete `aktuari/lifetable.py`, `aktuari/lifetable_compare.py`,
`aktuari/site/pages_lifetable.py`, `aktuari/site/lifechart.py`, `aktuari/site/static/life.css`, the `life_table`
config block and the call in `aktuari kira`. The rankings store and its receipts stay on the host.
