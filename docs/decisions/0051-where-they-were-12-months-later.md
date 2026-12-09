# 0051 — Where they were 12 months later

Status: accepted · 2026-12-09

## Context

The rank-band table (ADR 0038, on `/jadual-hayat/#rank-bands` since ADR 0039) and the "Coins like this one" card
(ADR 0041) give one number per cell (rank band × age band): the share of observations that left the ranking within
12 months. For a top-100 coin that number is small (4.8 % for new entrants, 1 % or less later), and it hides the more
common outcome: about half of the new top-100 entrants were still ranked a year later but below #100. A reader sees
"low exit rate" and does not see the fall.

## Decision

1. `aktuari/rank_outcomes.py` splits the SAME observations (one walk, `rank_hazard.walk`, shared with
   `rank_hazard.observations`; same exit rule, same cells, same `min_assets`; no API call) into four outcomes at the
   end of the window: left the ranking, still ranked in a lower rank band, in the same band, in a higher band.
   "Left" is the event of `rank_hazard`, so its share is the cell's rate exactly. An asset that did not leave is
   placed by its rank in snapshot t+12, or, when it is missing from that one snapshot only, by its rank in the latest
   of the last `life_table.exit_after_missing` snapshots it is in. Shares count observations (months) and add up to
   100 % per cell.
2. The site shows them in two places: a table `id="rank-outcomes"` inside `#rank-bands` (one row per rank band, all
   ages together, a stacked bar and the four shares; an outcome a band cannot have is a dash, not 0 %), and one
   stacked bar with its key in the card of every asset page and the client page (`asset-client.js` reads the shares
   from `aktuari.site.outcomes.client_data`; no second computation). The home hero card leaves it out to stay
   compact.
3. `tools/recompute_outcomes.py` recounts every cell and band from the raw stored pages (checking each body's SHA-256
   against its receipt) with its own code and compares; `tests/test_rank_outcomes.py` checks it, the 100 % sum, and
   that the "left" share equals the rate.
4. The rank-band rates, intervals, walk-forward test and every page number from ADR 0038–0050 are unchanged.

## Rollback

Delete `aktuari/rank_outcomes.py`, `aktuari/site/outcomes.py`, `tools/recompute_outcomes.py`,
`tests/test_rank_outcomes.py`, the `outcomes` keys in `locales/en.json` and `locales/ms.json`, the `.out-*` and
`.like-outcomes` rules in `life.css`, `outcomesPart` in `asset-client.js`, the `outcomes` call in
`pages_rankbands.section`, `likethis.card`, `likethis.client_shell` and `pages_client._setup`, then rebuild. The
`walk` helper in `rank_hazard.py` can stay (it returns the same observations).
