# 0014 — The site shows the inactive share

Status: accepted · 2026-11-23

## Context

ADR 0013 put the share of assets inactive on CoinMarketCap into the model, by quarter added, primary tag and chain.
The site still drew Kaplan–Meier curves on the home, group and asset pages. With real data those curves have no
deaths (ADR 0004), so publishing them would show every group at 100% for ever.

## Decision

- Home: the overall share with its 95% interval, the untracked count kept apart, a line saying CoinMarketCap gives no
  date for when an asset became inactive, and the share by quarter added as the chart.
- Charts (`aktuari/site/sharechart.py`, inline SVG drawn at build time, colours from CSS tokens): the quarter chart has
  one column per calendar quarter from the first to the last, so a gap stays a gap; a dot and a 95% whisker where the
  group has at least `share.min_n_per_group` assets, and a grey column of assets added under each quarter. Tags and
  chains are a dot-and-whisker row per group. Both draw the whole catalogue's share as a dashed line. A group page uses
  the same chart with its own group singled out.
- Group pages come from `model.share.groups`. A group under the minimum shows its counts and says why no share is
  given; the site never prints a share the model did not compute.
- Asset pages show each of the asset's groups with its share instead of survival at 12 and 24 months
  (`assets.horizons_months` is removed from config).
- The asset catalogue dates assets the way the share does (`share.birth_field`), so the quarter on an asset page is the
  quarter whose share counts it. The catalogue schema goes to 2; a catalogue of schema 1 is refused, and `aktuari
  kira` writes a new one.
- The download is `data/shares.csv` (dimension, group, n, inactive, share and interval; empty share cells for a group
  under the minimum). `curves.csv` is no longer published.
- Findings pages keep their curve rule until the findings are redefined for the share (PRD K9 under ADR 0004); with
  real data they currently list none.
- The curve read-out script, the life table and the curve figure module are removed from the site; the Kaplan–Meier
  code and its tests stay (ADR 0004).

## Rollback

Revert the commit that adds `aktuari/site/pages_cohorts.py` and `aktuari/site/sharechart.py`, regenerate the fixture
with `python tools/make_site_fixture.py`, run `aktuari kira` (the catalogue goes back to schema 1) and `aktuari bina`.
