# 0039 — Rank-band hazard on the site

Status: accepted · 2026-12-08

## Context

ADR 0038 computes, from the stored monthly rankings, the share of assets that left the ranking within the next 12
months by rank band and age, with a walk-forward test. It changed no page. A reader on one asset page wants the
number for that asset; a reader of the life table wants the whole table and to know whether it predicts.

## Decision

1. **Life table page** (`/jadual-hayat/`, section `id="rank-bands"`, rendered by `aktuari/site/pages_rankbands.py`
   and called from the life table page): rank bands as rows, age bands as columns, each cell's rate with its 95%
   interval; cells with fewer than `rank_hazard.min_assets` different assets say "too few". Under the table, the
   walk-forward test in one sentence (rates inside / below / above the forecast's interval) and, when most came in
   below, a sentence saying so plainly.
2. **Asset pages** (static and client): one sentence under the existing chance of leaving, read from the cell of the
   asset's rank in the latest snapshot and its months since the first ranked month (same age as the other
   sentences on the page). Only for assets ranked now whose first ranking is known (not in the first snapshot), and
   only when that cell has a number. Rank today, not the highest rank: the question is "what happens next to an
   asset where this one is now".
3. **Formatting:** rates below 10% keep one decimal (1.2%, not 1%), so small rates and their intervals keep their
   size; larger rates are whole numbers.
4. **Computed once per build** and kept on the life-table view; the client page gets the numbered cells (24 at most)
   in its existing inline data, no new file.
5. Texts in `locales/{en,ms}.json` under `bands`; bounds and the minimum stay in config `rank_hazard`.

## Considered

- Showing the asset's sentence for assets no longer ranked (at their last rank): rejected, the table is about
  assets ranked at month t, and an asset already out of the ranking has its own sentence (ADR 0031).
- A heat-map chart instead of the table: the table carries the interval, which a colour scale would hide.

## Rollback

Revert the release commit: the section, the sentence and the client data go; `aktuari/rank_hazard.py` (ADR 0038)
stays and changes no page. The live site is rebuilt by the usual deploy.
