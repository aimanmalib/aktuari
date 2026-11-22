# 0006 — Static site from a model of derived statistics

Status: accepted · 2026-11-22

## Context

The site (PRD S4, K15) must build offline from fixtures (`make check`, H3), show every page in English and Malay,
link every published number to the calls behind it (H6), and draw Kaplan–Meier curves without a JavaScript chart
library (K3). The real catalogue needs an API key that has not arrived yet, and bulk CoinMarketCap rows may not be
published (K18).

## Decision

- **A model document sits between the data and the site.** `aktuari/model.py` reduces assets + receipts to one JSON
  document of derived statistics only: counts by status, the overall curve (step points, life table rows from
  `site.life_table_months`, horizons, median with interval) and receipt metadata. `aktuari bina` renders a model;
  `aktuari kira` (K1) will write `paths.model` from the store. Because the model holds no per-asset rows, a model
  built from real data can be committed and served by the demo later without republishing CoinMarketCap data.
- **Offline fixture = synthetic catalogue.** `tools/make_site_fixture.py` builds `tests/fixtures/site/model.json`
  from a seeded synthetic catalogue (1,500 assets) plus the real keyless receipts. Any page built from a synthetic
  model carries a "Sample build" notice, and `/resit` states that none of the listed calls fed those numbers. A test
  fails if the committed fixture differs from a fresh build.
- **One folder per language.** English at `/`, Malay at `/ms/`, with the PRD's paths (`/kaedah/`, `/resit/`) in both.
  The header link goes to the same page in the other language and stores the choice in `localStorage` (try/catch); a
  small inline script in `<head>` follows a stored choice before first paint. Pages carry `hreflang` alternates.
- **Text never lives in code.** Interface strings come from `locales/{en,ms}.json`; the method prose from
  `kandungan/{en,ms}/method.md` (a small Markdown subset rendered by `aktuari/site/fmt.py`); every definition, threshold
  and horizon shown on `/kaedah/` is read from `config/aktuari.json`.
- **Charts are SVG drawn at build time** (`aktuari/site/chart.py`): a right-continuous step line, the 95 % band as a
  stepped polygon, direct labels at the configured horizons and the median guide. Two shapes (wide, narrow) are
  emitted and swapped by a media query so axis text stays legible on a 320 px screen. A 60-line vanilla script adds a
  crosshair and a reading line ("Month 18: 61.6% still active (95% CI …)"); the life table under the chart is the
  non-visual view of the same curve.
- **H6 by construction.** Every published number is rendered through one helper that makes it a link to
  `/resit/#data`; a test parses every page and fails on a `.num` that is not such a link (sabotage: rendering it as a
  `<span>` turns the test red).
- **Look: an actuarial almanac** (K15). Source Serif 4 (OFL, self-hosted) for everything, tabular lining figures in
  numbers and tables, a heavy-over-hairline rule on the masthead, 2 px rules over tables and hairlines between rows,
  small-caps labels. Two semantic colours only, validated for colour-vision deficiency on both surfaces with the
  dataviz palette checker: active `#0a8060` / inactive `#c0452c` on paper `#f6f2e9`; `#2ea383` / `#d9634a` on
  `#15161a` (dark mode follows `prefers-color-scheme`). Text always uses ink tokens. The one motion is a left-to-right
  clip-path reveal of the curve, off under `prefers-reduced-motion`. No blur, no `backdrop-filter`.
- **Assets are versioned by content** (`/static/base.css?v=<sha256[:12]>`, same for `data.css` and `site.js`), because Cloudflare caches CSS and JS for
  hours.
- **The builder only replaces folders it made** (marker file); it writes to a staging folder and swaps it in.
- **Pages not built yet are not linked.** Navigation and the 60-second check list only pages that exist; search,
  cohorts, fate, findings and the live call arrive in later slices and add their steps then.

## Consequences

- W2–W4 add pages by adding a function to `aktuari/site/pages.py`, a path to `PATHS` and strings to both locales.
- The fixture's numbers are synthetic by design; the notice disappears once `aktuari kira` writes a model from the
  store (`source.kind = "store"`), and `/resit` then marks the responses the numbers came from.

## Rollback

Revert the commits that added `aktuari/model.py`, `aktuari/site/`, `tools/make_site_fixture.py`,
`tests/fixtures/site/`, `kandungan/`, `e2e/shots.py` and the `site` target in the `Makefile`; restore the `bina`
"not built yet" branch in `aktuari/cli.py` and its test. Nothing else imports these modules.
