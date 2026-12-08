# 0048 — A list check page: several coins at once

Status: accepted · 2026-12-08

## Context

A reader who holds or watches several coins had to open one asset page per coin to read its "Coins like this one"
rate (ADR 0041). Every number such a check needs is already in the static search index (ADR 0040): status, the rank
in the latest monthly ranking and its month, and the rank band x age rate as the card prints it.

## Decision

1. A page `/semak/` (EN and `/ms/semak/`, page key `portfolio`, `aktuari/site/pages_portfolio.py`) with one text
   field for up to `portfolio.max_items` (20) symbols or CoinMarketCap ids, separated by spaces, commas, semicolons or
   new lines. `portfolio.js` matches each entry in the browser and fills one table line per entry: the asset (linked to
   its page), its CoinMarketCap status, its latest monthly rank and the rate with a bar scaled to the highest rate in
   the list. The section carries `id="portfolio"`.
2. Matching: an all-digit entry is a CoinMarketCap id when the id index has it (ADR 0030); otherwise, and for every
   other entry, an exact symbol, else an exact name, case-insensitive. When several assets share it, the one the
   search lists first is shown (active first, then the latest monthly rank, then id; the same order as ADR 0040) with
   a link to the search for the others. No prefix matching: a list check must not guess.
3. No new computation and 0 API calls. No total or average across the list: each line is the base rate of its own
   rank band and age, and the page says it is not a forecast and not advice. No safe or risky wording.
4. The list is kept in the address (`?q=`) so a checked list can be reloaded or shared. The example list behind the
   page's example link is `portfolio.example` in the config. The home hero links to the page under the search
   examples. The page is built only with the life table and the catalogue.

## Rollback

Delete `aktuari/site/pages_portfolio.py`, `aktuari/site/static/portfolio.js` and `portfolio.css`, the `portfolio`
entries in `context.PATHS`, `pages.PAGES`, `pages.instances` and `build.STYLESHEETS` and the `built` filter in
`aktuari/site/build.py`, the `pf-link` lines in `pages_home.opening`, the `portfolio` block of the config and of both
locales and `home.portfolio_link`, `tests/test_portfolio.py`, `e2e/portfolio.py` and the `portfolio` exclusion in
`tests/test_site.py`, then rebuild.
