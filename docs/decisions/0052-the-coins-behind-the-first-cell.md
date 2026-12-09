# 0052 — The coins behind the first rank-band cell

Status: accepted · 2026-12-09

## Context

The first cell of the rank-band table (ADR 0038, on `/jadual-hayat/#rank-bands`) reads 4.8 % on the live data: of the
months that assets ranked #1–#100 spent in their first 12 ranked months, 4.8 % were followed by the asset leaving the
ranking within 12 months. The number is computed from 917 different assets, but the page did not say which ones left.
A reader who wants to check the rate, or who simply asks "who were they?", had no way to see the names.

## Decision

1. `aktuari/site/top100_exits.py` lists every asset with at least one event in that cell, from the same walk
   (`rank_hazard.walk`), the same exit rule and the same bands as the rate; no second definition and no API call. The
   cell is the first rank band × the first age band of the config, so the list follows `rank_hazard.rank_bands` and
   `rank_hazard.age_bands_months`.
2. Per asset, for its first such month: the month it was first ranked, its best rank from then up to the last month
   it was ranked before it left, and that last month. A later return is not part of this exit; the asset's own page
   shows its whole rank history (ADR 0034).
3. Order: best rank first, then the month first ranked. At most `rank_hazard.top_exits_max` rows (config, 200; the
   live list has 125), and the summary always counts all of them. Assets in the catalogue link to their page; the few
   2013 ids found in old rankings only are named by id, without a link.
4. It is shown as a closed `<details id="top100-exits">` under the table `id="rank-outcomes"`, EN + MS, so the page
   keeps its length until a reader asks for the names.
5. Tests: `tests/test_top100_exits.py` (by hand on small rank series; on the fixture the listed ids are exactly the
   assets with an event in the first cell of `rank_hazard.observations`; the config cap). Browser check:
   `e2e/exits.py`.

No rate, interval or other page number changes.

### Correction (release 1.1.57)

The first wording put "{n} of the {all} such coins" next to "the 4.8 %", which reads as if 4.8 % were a share of
coins (125 / 917 is 13.6 %). The rate is a share of months: events / observations of the cell. The text now gives the
cell's events and months, says that the rate is their ratio, counts the coins that left separately, and links to the
rank-band table by its anchor (`#rank-bands`) instead of "the table above" (the table right above the list is the
12-months-later table). The summary no longer carries the "left the ranking" colour swatch of that table, which is a
share of coins. `tests/test_top100_exits.py` checks that the text holds the cell's event and month counts and is not
shaped "n of all coins, the rate %".

## Rollback

Delete `aktuari/site/top100_exits.py`, `tests/test_top100_exits.py`, `e2e/exits.py`, the `exits` keys in
`locales/en.json` and `locales/ms.json`, `rank_hazard.top_exits_max` in `config/aktuari.json` and its line in
`aktuari/config.py`, the `.exits` and `.top100-exits` rules in `bands.css`, and the `top100_exits.section` call in
`pages_rankbands.section`, then rebuild.
