# 0015 — Asset pages and the receipts page at real scale

Status: accepted · 2026-11-23

## Context

The first build from real data (K1b, snapshot 2026-11-23T09:30:20Z) wrote one page per asset per language for all
39,348 catalogue assets: 78,868 pages, 1.1 GB, 6 to 16 minutes on the shared host. The daily refresh keeps the live
site, the previous site and the one being built, about 3.3 GB on a disk that is over 90% full. 29,709 of those assets
are untracked: CoinMarketCap gives them no listing status that the share can use, and every share leaves them out.

The receipts page listed all 404 calls of a full fetch in one table: 109,140 px tall on desktop and 387,132 px on a
320 px phone. A reader who wants to check one number has to scroll past hundreds of `info` batches.

ADR 0008 named the first fix in its rollback section: stop writing every asset page.

## Decision

- **Asset pages only for the statuses in `assets.page_statuses`** (config; now `active` and `inactive`, the assets the
  share counts). Untracked assets stay in the search index, so a search for a shared symbol still lists every asset
  under it; their result row has no link and says "no page: left out of every share". Similar assets are picked only
  from assets that have a page, so no link on an asset page leads nowhere.
- **The receipts page sums the calls by endpoint first**: calls, credits, HTTP statuses with counts, how many fed the
  numbers, and the time span. Each endpoint's calls follow in a folded list (`<details>`). A list of up to
  `receipts.open_up_to` calls starts open; a longer one starts closed. A link to one receipt (`#r-<first 12 hex of the
  SHA-256>`) or to one endpoint opens the fold that holds it (`site.js`), so links into the page keep working.
- Every receipt row is still on the page; nothing is dropped.

## Measured (real snapshot 2026-11-23T09:30:20Z, build host)

| | Before | After |
|---|---|---|
| Pages | 78,868 | 19,450 |
| Size on disk | 1.1 GB | 302 MB |
| Build wall time | 6 min 28 s and 16 min 28 s | 80 s |
| Receipts page, desktop 1440 px | 109,140 px | 2,579 px |
| Receipts page, iPhone 13 (WebKit) | — | 5,250 px |
| Receipts page, 320 px | 387,132 px | 6,126 px |

## Rollback

Add `untracked` to `assets.page_statuses` to build every asset page again (no code change; the search links follow
the same list). To restore the flat receipts table, raise `receipts.open_up_to` above the number of calls of the
largest endpoint, which opens every list, or revert `aktuari/site/pages_receipts.py` to the single table in
`aktuari/site/pages.py` before this ADR.
