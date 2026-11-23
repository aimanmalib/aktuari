# 0008 — Asset search and one static page per asset

Status: accepted · 2026-11-22 · asset pages narrowed to the share's statuses by ADR 0015

## Context

PRD K10 asks for a client search index split by the first character of the symbol (a–z, 0–9, other), loaded only when
the reader types, and an asset page with status, first and last data dates, cohort, the share of its cohort still
active at 12 and 24 months with intervals, the 10 most similar assets with their fate, and a button that asks the
server for the live CoinMarketCap call (`/api/bukti/<id>`, built in W4). K18 forbids publishing CoinMarketCap rows in
bulk. The site model (ADR 0006, 0007) holds derived statistics only, so asset rows need their own document.

## Decision

- **A separate asset catalogue** (`aktuari/catalogue.py`, config `paths.catalogue`, fixture
  `paths.fixture_catalogue`): one row per asset with only `id, symbol, name, status, birth, birth_source, last` and the
  three group keys. `aktuari kira` (K1) writes it next to the model; `tools/make_site_fixture.py` writes the offline
  fixture from the same synthetic assets as the model, with neutral symbols (a letter or digit, then a digit) and one
  symbol shared by several assets to exercise the case of many assets with one symbol.
- **Similar assets are computed at build time**: same birth quarter, primary tag and chain group, only assets the
  curves use (not untracked, with a start date), the `assets.similar_count` nearest first-data dates.
- **Search index**: one JSON file per shard under `/<search.index_dir>/`, each entry
  `[id, symbol, name, status, first data date, chain key]`. An asset is listed under the first character of its symbol
  and of its name, so a name search works too. Files carry one content hash (`?v=`) in the page that fetches them.
  The index is not offered as a download.
- **One static page per asset per language** at `/aset/<id>/`. Static pages keep the site independent of API credits
  and of the server; the page functions are pure, so they can also be rendered on request.
- **Horizons no group member has reached** show "not yet reached" instead of repeating the curve's last value.
- **Search runs in vanilla JS** (`site.js`): the query's first character picks the shard; exact symbol matches first,
  then symbol prefix, then name prefix, then by first data date; at most `search.max_results` rows. Results are built
  with text nodes, never HTML from the index.

## Measured cost (fixture, 5,000 assets)

10,146 HTML pages (10,000 asset pages), 148 MB on disk, `aktuari bina --fixture` 27 s wall time on the shared host.
Search index 37 files, largest 10.9 KB. The real catalogue is several times larger (K1 will measure it).

## Rollback

If the real catalogue makes the build or the disk use too large, render asset pages on request in `aktuari layan`
with the same `pages_assets.asset` function and stop writing `/aset/` at build time; the search index and the links
stay the same. To remove the feature: drop `assets_document` from `build.build`, and the site builds as before W3
(the search page then says the index is not built).
