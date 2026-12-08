# 0042 — Survivorship bias, measured on the life table

Status: accepted · 2026-12-08

## Context

A life table drawn from a list of coins that exist today only sees the survivors: assets that left the ranking
mostly stopped being listed as active, so they drop out of such a list. Aktuari's life table (ADR 0031) counts every
asset that was ever in a monthly ranking since 2013-05, including those that left. The page said so in words but did
not show what the difference does to the numbers.

## Decision

1. `aktuari/survivorship.py` counts the life table twice at one age (`survivorship.months`, 24):
   - survivors only: the assets whose listing status in the latest catalogue is in `survivorship.statuses`
     (`["active"]`);
   - every asset on the curve; this number must equal the life table's own share at that age (`matches_table`).
   Both use the life table's rules and code (`lifetable.outcome`, Kaplan-Meier with Greenwood log-log 95% bands,
   first snapshot left out, no share below `life_table.min_at_risk`). An asset ranked once but missing from the
   catalogue has no status today and is counted only in the every-asset number.
2. It reads the asset spells kept in the life-table document and the catalogue's status: no API call, no raw data
   published, computed once per site build.
3. `/jadual-hayat/` gets the section `id="survivorship"` (after the table by entry year): one sentence per count with
   its interval, two bars on one scale, and how many of each group left the ranking. The "Coins like this one" card
   links to it.

Measured on 2026-12-08 from the stored rankings: active today only → 999 per 1,000 still ranked at 24 months
(998–1,000; 7,736 assets, 5 left); every asset → 398 per 1,000 (393–404; 34,314 assets, 25,779 left).

## Rollback

Remove the `{pages_rankbands.survivorship(ctx)}` call in `aktuari/site/pages_lifetable.py` and the
`survivorship_link` call in `aktuari/site/likethis.py`, then rebuild; the life table is unchanged. To remove the
feature, also delete `aktuari/survivorship.py`, the survivorship functions in `aktuari/site/pages_rankbands.py`, the
`survivorship` config block (and its check in `aktuari/config.py`), the `surv` locale keys, `.surv-bars` in
`bands.css` and `tests/test_survivorship.py`.
