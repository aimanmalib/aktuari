# 0025 — Three-status census: the share active out of every listed asset

Status: accepted · 2026-12-05

## Context

The site's headline number is the share inactive on CoinMarketCap among assets that are active or inactive
(ADR 0004, 0013). Untracked assets are counted but left out of that share (PRD K6). On the 4 December snapshot that
leaves out 29,907 of 39,418 listed assets.

CoinMarketCap's API changelog defines untracked as a third listing state between active and inactive, added in
v1.15.0 on 10 July 2019 ("now expose a 3rd listing state of `untracked` between `active` and `inactive`"). Assets
added before that date had only two states available, so most of them that are not active today are inactive; most
assets added since then that are not active today are untracked. The inactive share by year added therefore measures
partly when each label came into use, not only how many assets stopped being active.

A measure that does not depend on which of the two non-active labels an asset carries is the share **active** out of
every listed asset. It needs no new API call: the snapshot already holds every asset from `/v1/cryptocurrency/map`
under each listing status, with `date_added` from `/v2/cryptocurrency/info`.

## Decision

- `model["census"]` (model schema 6), computed in `aktuari/share.py` from the same asset records as the inactive
  share: counts by listing status (`api.map.listing_statuses`), the total, and the share active with a Wilson
  interval, overall and per calendar year of `date_added`.
- Untracked stays its own status. It is never added to the inactive count, and the inactive share and its findings
  are unchanged (K6). The census is reported beside them, not instead of them.
- Settings in `config/aktuari.json` under `census`: `year_field` (must equal `share.birth_field`, the only date the
  asset records carry), `active_status`, `confidence_level` and `min_n_per_year` (a year with fewer assets keeps its
  counts but has no share).
- An asset with a status outside `api.map.listing_statuses` is counted under `other_status` and left out of the
  census, so a new status from the API cannot silently change the totals. An asset without `date_added` counts in
  the overall row and under `no_year`.
- `tools/recompute.py` recounts the census from the raw responses with its own code and compares every count, share
  and bound (PRD H7).
- The census describes status today by year added. It says nothing about why an asset is untracked or when it
  stopped being active (PRD K9: numbers and definitions only).

## Result

Measured on the 4 December 2026 snapshot (`2026-12-04T19:00:40Z`); see "Census" in `docs/TEST-RESULTS.md`.

## Rollback

Revert the commit and rebuild the model (`python -m aktuari kira`); the site does not read `model["census"]` yet, so
removing it changes no page. Schema 5 models stay readable by the previous image, and
`deploy/deploy.sh --rollback` returns to it.
