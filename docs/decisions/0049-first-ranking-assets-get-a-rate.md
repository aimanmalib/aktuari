# 0049 — Assets ranked since the first monthly ranking get a rate

Status: accepted · 2026-12-09

Supersedes: ADR 0041, only the part on assets ranked in the first monthly ranking
Menindih: aktuari#ADR-0041

## Context

The "Coins like this one" card (ADR 0041), the search index rate (ADR 0040) and the list check (ADR 0048) read the
cell of an asset's rank band today and its months since its first monthly ranking (ADR 0038/0039). An asset that was
already ranked in the first stored ranking (2013-05), such as Bitcoin (id 1) or Litecoin (id 2), got no rate: its
first ranked month is not known, so the card said "how long it has been ranked is not known". A reader checking the
best-known coins saw "No rate" next to every one of them.

The age of such an asset is not unknown; it is left-censored. It has been ranked for at least the months since the
first ranking (163 months on 2026-12). The age bands are lower bounds and the last one is open
(`rank_hazard.age_bands_months`, now 48 months or more), so an age of at least 163 months lies in the last band.

## Decision

1. An asset ranked in the first monthly ranking and in the latest one is looked up like any other ranked asset, at
   its least age: the months since the first ranking. In the stored rankings that is the last, open age band. One
   rule in one place (`likethis.reason`); the search index (`search_index._rank_now`) and the client card
   (`asset-client.js`) use the same lookup and only read the result.
2. The card adds one sentence, `like.first_ranking` (EN and MS): "Ranked since before the first monthly ranking
   (2013-05), so for at least 163 months." The list check's "no rate" wording no longer names first-ranking assets.
3. The rank-band table is not changed: first-ranking assets still contribute no observations (their age at each
   snapshot is not known), so every cell is the same with and without them (`tests/test_first_ranking.py`).
4. A first-ranking asset that is not in the latest ranking still gets "No rate" with the reason (`none_gone`).

## Rollback

Restore the `spell["before"]` check in `aktuari/site/likethis.py` `reason` (returning a no-rate reason) and in
`aktuari/site/search_index.py` `_rank_now`, the `s[5]` early return in `asset-client.js` `likeCard`, the
`like.none_before` sentence in both locales in place of `like.first_ranking` and the old `portfolio.no_rate_other`
wording, delete `tests/test_first_ranking.py`, then rebuild.
