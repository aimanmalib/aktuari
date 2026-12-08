# 0040 — Search order by the latest monthly rank

Status: accepted · 2026-12-08

## Context

Up to release 1.1.29 the search box ordered results by an exact symbol or name match, then symbol prefixes, then
name prefixes, and broke ties by the date the asset was added (oldest first), then by id. Many symbols are shared
by dozens of tokens: typing "pepe" listed the oldest token with the symbol PEPE, not Pepe, which is ranked in the
latest monthly ranking; "sol", "trump" and "luna" had the same problem (Solana, OFFICIAL TRUMP and Terra came
lower). Each result also showed "#<id>", which readers took for a rank.

## Decision

1. **Order** (`aktuari/site/static/site.js`, between `search-order:begin` and `search-order:end`): an exact symbol
   or name match first; then active assets; then by the rank in the latest monthly ranking (unranked last); then
   symbols that start with the query, then names that do; then by id.
2. **Index fields** (`aktuari/site/search_index.py`, `_rank_now`): when the life table is built, each search index
   row gains two fields, `[rank, "YYYY-MM"]` from the latest ranked month, or `[0, ""]` when the asset is not in
   that month's ranking (never ranked, or no longer). No API call: the stored monthly rankings are the source.
3. **Label**: each result shows "rank #N (YYYY-MM)" when ranked in the latest month, else "id N"; the bare "#<id>"
   goes. Texts in `locales/{en,ms}.json`.
4. **Tests**: `tests/test_search_order.py` runs the order under Node on a frozen fixture and fails when the order
   falls back to the date tie-break; `e2e/search.py` checks the first result in the browser.

## Considered

- Ordering by the highest rank ever held: rejected, an asset that left the ranking years ago would come before one
  ranked today, which is the opposite of what a reader typing a symbol usually wants.
- Ordering by market cap from a live API call: rejected, the site makes no API call at read time (PRD K10).

## Rollback

Revert the 1.1.30 release commit: `site.js` gets back `rank()` (exact, symbol prefix, name prefix) with the
added-date and id tie-break and the "#<id>" label; `_rank_now` and its use in `render()` go from
`search_index.py`, so index rows return to six fields; remove `tests/test_search_order.py` and `e2e/search.py`.
The live site is rebuilt by the usual deploy.
