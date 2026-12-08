# 0044 — The cohorts page leads with the share active out of every listed status

Status: accepted · 2026-12-08

## Context

The `/kohort/` page opened with the census by year added and then the share inactive on CoinMarketCap by quarter
added, primary tag and chain (ADR 0004, 0013). The inactive share leaves untracked assets out, and most assets that
stopped being active are untracked, not inactive: inactive is mostly a label of the years before 2019 (ADR 0025).
So the first group comparison a reader met on the page was the one most shaped by labelling. The census already
measures the share active out of all three statuses, but only per year added.

## Decision

1. The model's `census` section gains `groups`: for every dimension except the quarter (the census years already
   cover time), one row per group with the counts by status and the share active out of all three statuses, with a
   Wilson 95% interval. Groups are the same as the inactive share's (`Grouper`), in the same order; a group below
   `census.min_n_per_year` keeps its counts and gets no share. No new API call: the counts come from the stored
   catalogue snapshot.
2. The first `<h2>` of `/kohort/` is `id="c-active-share"`: one ladder chart each for year added, primary tag and
   chain (wide and narrow shapes, the dashed line is the share of all listed assets), and one table with the tag and
   chain rows. The census section follows; the inactive share charts come last, and the quarter section opens with
   one sentence on the label era (the same numbers as the census caption).
3. The page title and lede now name the active share first, in English and Malay.

A model written before this change has no `census.groups`; the page then builds as before, without the new section.

## Rollback

Remove `census_groups` from `aktuari/share.py` and its use in `aktuari/model.py`; remove `active_section` and its
helpers from `aktuari/site/pages_cohorts.py` and the `active.*`, `cohorts.inactive_note` locale keys; restore the
old `cohorts.title` and `cohorts.lede`; regenerate the fixture with `python tools/make_site_fixture.py`; delete
`tests/test_site_active_share.py` and the census groups test in `tests/test_share.py`; set the note count in
`tests/test_site.py` back to one per dimension plus one. Recompute and rebuild.
