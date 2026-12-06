# 0029 — Findings within one year added, shared symbols, and a group for derivatives listings

Status: accepted · 2026-12-06

## Context

The two findings the site led with (ADR 0016) compare inactive shares: no platform 79.3% against Solana 0.1%, no tag
67.8% against `solana-ecosystem` 0.0%. Both measure when the inactive label was in use: 1,620 of the 1,751 inactive
assets were added before 2019, and since API v1.15.0 (July 2019) CoinMarketCap lists assets it does not track as
untracked instead. The census (ADR 0025) already has a measure with the same meaning in every year: active out of
every listed asset. Two more facts in the snapshot needed no new call: a symbol is shared by many assets (`info`
with `symbol=BTC` answered 14 assets), and 313 listings added in 2026 with no `platform` are named
"… (Derivatives)", so "no platform" is not the same as "a coin with its own chain".

## Decision

- New rule, `aktuari/year_findings.py`: two chain groups, or two tag groups, added in the same calendar year,
  compared on the share active out of every listed asset of that year and group (untracked included). The
  thresholds are the existing `findings` block: at least `min_n_per_group` (500) each, Wilson intervals that do not
  overlap, a gap of at least `min_diff_points` (10), largest gap first, no group (year, dimension, key) in more than
  `max_per_group` findings, at most `max_count` (5). `year_findings.dimensions` names the dimensions;
  `year_findings.exclude_current_year` leaves the snapshot's year out, because a listing added this year may not
  have market data yet. No threshold was changed after seeing the result. The test is the pooled two-proportion test
  of ADR 0016 on the active count. Model schema 7, section `year_findings`. The chosen findings are shown in the
  order of `year_findings.dimensions` (chain first, then by gap): `platform` is a field of the asset, a tag is
  CoinMarketCap's editorial label. The order does not change which pairs are chosen.
- The site leads with these findings: the home page findings band and the first list on `/dapatan/`. The inactive-share
  findings stay, under the heading "Inactive is a label CoinMarketCap used before 2019", with the quarter chart.
  Home section headings state numbers (the census run of years under `site.home_census_below` active, the first year
  finding, the shared-symbol count, the label era). The hero no longer states the inactive share.
- Tags are CoinMarketCap's own; an ecosystem tag may be added when CoinMarketCap starts tracking an asset, so a tag
  finding can partly reflect how tags are given. The method page says so.
- New section `symbols` (`aktuari/symbols.py`): over every listed asset, symbols compared without case: unique
  symbols, symbols used by more than one asset, assets that share, the same among active assets, the
  `symbols.top_n` most shared and the `symbols.spotlight` symbols. Page `/simbol/` (`aktuari/site/pages_symbols.py`),
  one sentence on the home page, one line on each asset page ("N other listed assets use the symbol …").
- Chain groups: an asset with no `platform` whose name ends in one of `groups.chains.derivatives_name_suffixes` goes
  to the group `groups.chains.derivatives_key`, listed after "No token platform". The no-platform group is renamed
  "No token platform" (its key `native` and its page path stay).
- `/kaedah/` no longer says there is no lifetime to draw: `map` has no end date, `listings/historical` gives the
  months an asset was ranked (ADR 0028), and that table is not built here yet.
- `tools/recompute_years.py` recounts the year groups, the findings and their selection, and the symbol counts from
  the raw bodies; `tools/recompute.py` calls it.

## Rollback

Set `year_findings.dimensions` to `[]` to drop the year findings (the home page falls back to the census title and
the findings page to "no two groups pass"). To remove the change fully: revert the commit that added this ADR; the
model goes back to schema 6, the derivatives listings rejoin the no-platform group, and the inactive-share findings
lead again. No data is fetched or deleted by this change.
