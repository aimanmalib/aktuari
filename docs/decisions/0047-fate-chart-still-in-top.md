# 0047 — Marking the share still in today's top 100 on the fate chart

Status: accepted · 2026-12-08

## Context

`/nasib/` draws one stacked bar per historical top-100 snapshot: the share now active, now inactive, and untracked
or no longer listed (PRD K8). "Still in the top 100 today" was a table column and a sentence only, so the chart
showed that most old top-100 assets are still active, but not that few of them are still near the top: of the top 100
of 2014-07-01, 6 are in today's top 100; of 2021-01-01, 36.

## Decision

1. `bars.render` takes an optional `inner` row field: a count drawn as a thin band (30% of the bar height, class
   `bars-inner` plus the field name, here `still-top`) from the left edge of the bar, centred in its height. The fate
   page passes `inner="still_top"`. The count comes from `fate.row` (an active asset ranked within the top list
   today), so it is a subset of the active segment and the band always lies inside it.
2. The band is filled with the ink token (dark on the light theme, light on the dark one), so it reads against the
   active colour in both themes without a new colour. It has its own legend entry and the chart description names it,
   EN and MS.
3. No new computation and 0 API calls: the numbers are the existing `still_top` counts of the fate table.

## Rollback

Remove `inner="still_top"` from the `bars.render` call and the `legend_still_top` legend line in
`aktuari/site/pages_fate.py`, then rebuild. To remove the option, also delete the `inner` branch and `INNER_SHARE` in
`aktuari/site/bars.py`, the `.bars-inner` and `.swatch-still-top` rules in `groups.css`, the `fate.legend_still_top`
keys and the added sentence of `fate.chart_desc` in both locales, and `tests/test_bars_inner.py`.
