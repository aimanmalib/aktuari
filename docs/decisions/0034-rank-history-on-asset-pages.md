# 0034 — Rank history and the chance of leaving on every asset page

Status: accepted · 2026-12-07

## Context

The life table (ADR 0031) tells an asset page how long the asset has been in CoinMarketCap's monthly ranking and how
many assets of its entry year lasted that long. It did not show where the asset ranked: a coin still listed whose
rank fell from the top 30 to the 300s, or a coin that peaked in the top 10 and left the ranking a year later, read the
same as a quiet coin with the same number of months. A reader who types a coin wants its own story first.

The 243 stored `listings/historical` pages (ADR 0028) already carry `cmc_rank` for every asset in every month from
May 2013. Reading them takes about a minute (62 s measured on the host for 34,321 assets).

## Decision

- **Data, no new call.** `aktuari/rank_history.py` reads `cmc_rank` from the same stored bodies the life table reads
  and adds a `ranks` part to the life-table document: per asset, its rank in every month from its first to its last
  ranked month, 0 where it is missing. Like the spells, the part is reused when the stored bodies are the same list
  of SHA-256 digests. `aktuari kira` writes it; the build refuses a part that does not match the spells.
- **Facts.** Highest rank and the first month it was reached; the rank in the latest snapshot when still ranked,
  otherwise the last ranked month and rank.
- **Chance of leaving.** For an asset ranked now for `a` months (not one already in the first snapshot), the share of
  assets ranked at least `a` months that left within the next `rank_chart.exit_window_months` (12):
  q = 1 − S(a − 1 + 12) / S(a − 1) on the life table's own Kaplan–Meier curve (same entry and exit rules, same
  assets). The 95% interval puts the Greenwood sum between the two ages, G(a − 1 + 12) − G(a − 1), on the same
  log-log scale as every other band. An age is given only while at least `life_table.min_at_risk` assets are at risk
  at the end of the window; otherwise the page says too few assets have been ranked that long.
- **Chart.** `aktuari/site/rankchart.py` draws one shared frame for every asset: the timeline from the first to the
  last snapshot, the rank on a log scale from #1 (top) to `rank_chart.max_rank`, gridlines at `rank_chart.rank_ticks`.
  Missing months are gaps. The highest rank carries the active dot and its number, the last ranked month a hollow
  dot. One shape for every screen (see Consequences). Numbers in the sentences link to the ranking calls on the
  receipts page.
- **Pages.** Static asset pages (active and inactive, ADR 0015) get the chart at build time. The client page
  (`/aset/?id=`, ADR 0030) gets the same empty frame; its rows in the life index (blocks of `search.id_bucket` ids)
  carry the monthly ranks as a seventh field only for assets without a static page, and its script draws the line
  with the same arithmetic. No bulk download and no CSV of the ranks.
- Values (window, scale, ticks) live in `config/aktuari.json` `rank_chart`; sentences in `locales/{en,ms}.json`
  `rank`.

## Consequences

- The life-table document grows by about 4 MB on the live data (34,321 rank series, 4.8 MB in all); the fixture
  keeps one series in four to stay small.
- The change was held to a limit: the built site may not grow by more than 20%. The first release (1.1.8) put two
  inline SVGs on each static asset page (wide and narrow, about 7 KB) and the site folder went from 405 MB to
  537 MB (+33%). Release 1.1.9 keeps one SVG: the viewBox scales with the column, life.css sets the text size in
  viewBox units per screen width, coordinates are whole units and the line is written in relative steps. Measured
  on the same snapshot: 467 MB on disk (+15%), 378.4 MB of file content against 319.6 MB before the chart (+18.4%);
  `/aset/4195/` 18,537 bytes against 15,293 (docs/TEST-RESULTS.md).
- The rank numbers sit just above their gridlines inside the plot, so the left margin does not depend on the text
  size; a peak at #1 is labelled in the top margin, to the right of the gridline's own "#1".

## Rollback

Remove the `{rankchart.section(...)}` lines from `aktuari/site/pages_assets.py` and `aktuari/site/pages_client.py`
and rebuild (`aktuari bina`): the pages return to the life line alone. The `ranks` part can stay in the document;
nothing else reads it. To drop it too, revert the commit that added `aktuari/rank_history.py` and run `aktuari kira`.
