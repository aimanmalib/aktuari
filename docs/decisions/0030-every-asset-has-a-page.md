# 0030 — Every asset has a page; asset pages lead with their year added

Status: accepted · 2026-12-06

Amends: ADR 0015 (asset pages for active and inactive assets only)

## Context

ADR 0015 dropped the static pages of untracked assets: one page per asset made the build 78,868 pages and 1.1 GB.
The search still listed them, as plain text marked "no page: left out of every share". Untracked is 29,907 of the
39,419 listed assets, including most of the names a reader is likely to type (BitConnect, id 1513; SafeMoon, 35737;
Squid Game, 13276), so the most common search ended at a row that could not be opened.

The asset pages also led with the share of each of the asset's groups that is inactive on CoinMarketCap. That share
mostly measures when the asset was added (ADR 0029): the inactive label was in use before mid-2019. The census
(ADR 0025) has the measure that means the same thing in every year: active out of every listed asset.

The similar-assets list skipped untracked assets and only counted them in a caption, so a 2023 meme coin's ten
"most similar assets" were all active, while most assets like it are untracked.

## Decision

1. **One client-rendered asset page, `/aset/?id=<id>`** (`aktuari/site/pages_client.py`, `static/asset-client.js`),
   built once per language. Its script reads the asset's row from a new **id index**: one JSON file per block of
   `search.id_bucket` (500) ids under `/<search.index_dir>/<search.id_dir>/`, each row
   `id, symbol, name, status, birth, last, quarter, tag, chain` (`catalogue.ID_FIELDS`). The search shards are keyed
   by first character, so a link that names only the id needs its own index. The page fills itself from
   `<template>` parts rendered by the build in that language (the year strip of every census year, the lede and
   status badge of every status, the group-share row of every group), so numbers and words are formatted exactly as
   on static pages. An id with a static page is sent to it; an id not in the snapshot says so.
2. **Search links every result**: assets with a static page to it, the others to the client page. The phrase
   "no page: left out of every share" is removed.
3. **Every asset page leads with its year added**: "555 of the 5,109 assets CoinMarketCap added in 2023 are active
   today (10.9%)" from `model.census.years`, one square per percent in status order (the home census at the scale
   of one year), the three counts, then the inactive count with the note on what the label means.
4. **Similar assets of any status** in `assets.similar_statuses` (active, inactive, untracked), each linked to its
   page and showing its status, with one line for the whole group: "N other assets share its quarter, primary tag
   and chain: a active, b untracked."
5. **`/api/bukti/<id>` for an id CoinMarketCap does not know** answers HTTP 404 with reason `unknown_id` and the
   receipt of the call, instead of 502 `cmc_error`. The only parameter sent is the id, so an HTTP 400 from
   CoinMarketCap means the id is unknown; other errors stay 502.

No API call is added; the build stays one page per active and inactive asset plus one page per language.

## Consequences

- The id index adds about 86 files and a few MB to the build (measured in `docs/TEST-RESULTS.md`, PK2).
- The client page needs JavaScript, like the search that leads to it; without it, the page says so.
- The client page shows the year strip, the record and the group shares, but not the similar-assets list or the
  symbol line, which need the whole catalogue.

## Rollback

Set `assets.similar_statuses` to `["active", "inactive"]` to list only assets with a static page as similar. To
remove the client page, drop `asset_client` from `PATHS`/`PAGES` and the id files (`Assets.id_shards`), and link
untracked search results to nothing again (`site.js`); the year strip is one call in `pages_assets.asset`. To
return 502 for unknown ids, remove `UNKNOWN_ID` from `aktuari/proof.py`. No data is changed by any of these.
