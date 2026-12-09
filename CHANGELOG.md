# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [1.1.58] - 2026-12-09

### Added

- The home page's 60-second check is now the "For judges" section (`id="for-judges"`, ADR 0053): under its intro, links
  to the slide deck (PDF), how it is built and how to run the tests, from config `site.for_judges`, in EN and MS. The
  README "For judges" section links the deck, `make check` and `demo/run.sh --check`. 553 tests.

## [1.1.57] - 2026-12-09

### Fixed

- The list under the rank-band tables of `/jadual-hayat/` (ADR 0052) said "125 of the 917 such coins, the 4.8 %",
  which reads as a share of coins (125 / 917 is 13.6 %). The 4.8 % is a share of months: the text now gives the
  cell's events and months, links to the rank-band table instead of "the table above", and counts the coins that
  left separately, in EN and MS. The colour swatch of the 12-months-later table is gone from the list's summary.

## [1.1.56] - 2026-12-09

### Added

- The coins behind the 4.8 % (ADR 0052): under the rank-band tables of `/jadual-hayat/`, a closed list
  `id="top100-exits"` names every coin ranked #1–#100 in its first 12 ranked months that then left the ranking within
  12 months: 125 of the 917 such coins, with the month each was first ranked, its best rank before leaving and its last
  ranked month, each linked to its asset page (121 of 125; four 2013 ids appear in old rankings only). Same walk, exit
  rule and cell as the rate, no API call; the row cap is `rank_hazard.top_exits_max` in config.
  `tests/test_top100_exits.py`, `e2e/exits.py`; 550 tests.

## [1.1.55] - 2026-12-09

### Added

- "Where they were 12 months later" (ADR 0051): the rank-band observations split four ways at the end of the 12 months
  (left the ranking, a lower rank band, the same band, a higher band), from the same walk and exit rule as the
  rank-band rate, so the "left" share is that rate. A table `id="rank-outcomes"` on `/jadual-hayat/#rank-bands` (one
  row per rank band: of all the months an asset spent in the top 100, 2.2 % ended with it out of the ranking a year
  later and 38 % with it below #100) and a
  stacked bar in the "Coins like this one" card of every asset page and the client page. `tools/recompute_outcomes.py`
  recounts it from the 243 raw stored pages: 120 counts, 0 differences. `tests/test_rank_outcomes.py`; 542 tests.

## [1.1.54] - 2026-12-09

### Changed

- List check `/semak/`: each rate bar is now the rate itself on a 0-100 % track (ADR 0050), the same length for a
  coin in any list. Before, the bars were scaled to the highest rate in the list, so TRUMP at 9.6 % filled the whole
  track next to PEPE at 1.0 %. Small non-zero rates keep a 1.5 % sliver. `tests/test_portfolio.py`
  `test_bar_width_is_absolute`; 531 tests.

## [1.1.53] - 2026-12-09

### Changed

- One demo video everywhere: the 85-second v5 cut recorded on 8 December 2026 (https://youtu.be/HqVG4zkTdXo). README
  and README.ms.md headers and required-items table, the home page check ("Watch the 85-second demo", config
  `demo_video`) and the deck's last slide (`docs/deck.pdf` regenerated with the project theme). No link to the v4 cut
  is left in the repository.
- The two opening paragraphs of README.md and README.ms.md describe the site as it is now: monthly rankings since
  2013, the life table and search on the home page, and the "Coins like this one" card on every asset page.
- Page meta description and `og:description` (English and Malay) say what a visitor can do: type a coin and see how
  often coins of its rank and age left the ranking within 12 months.
- Dependabot opens no pull requests while the entry is judged (`open-pull-requests-limit: 0` for both ecosystems).

## [1.1.52] - 2026-12-09

### Changed

- Assets ranked since the first monthly ranking (2013-05) and still ranked today, such as Bitcoin and Litecoin, now
  get a rate (ADR 0049). They have been ranked for at least the months since that ranking, so the "Coins like this
  one" card, the search result and the list check `/semak/` read the cell of their rank band today in the last, open
  age band (48 months or more), and the card says "Ranked since before the first monthly ranking (2013-05), so for at
  least 163 months." The rank-band table itself is unchanged. `tests/test_first_ranking.py` (5 tests); 530 tests.
- Build log and test results: shorter tool notes.

## [1.1.51] - 2026-12-08

### Fixed

- Deck theme restored: 1.1.50 regenerated the deck without the project stylesheets, so every slide fell back to
  a generic dark theme and fallback fonts. `deck/kandungan.json` now names the four stylesheets itself
  (`aktuari/site/static/token.css`, `base.css`, `kit.css`, `deck/theme.css`), so a plain regeneration always uses
  the site's paper and ink colours and the Figtree and Geist Mono fonts. `docs/deck.pdf` regenerated; the slide 6
  chart from 1.1.50 is unchanged. No numbers changed.

## [1.1.50] - 2026-12-08

### Fixed

- Deck slide 6: the top 100 fate chart keeps one row per year (each January top 100, 2014 to 2026) at a larger
  label size, so it fills its frame as a landscape picture and its year labels stay legible in the PDF. The caption
  adds what the chart shows: red (inactive) sits only in the 2014 to 2018 lists. `e2e/deck_charts.py`;
  `docs/deck.pdf` regenerated. No numbers changed.

## [1.1.49] - 2026-12-08

### Changed

- The deck shows the site's own charts: slide 3 the life table curves, slide 4 the 2021–2023 rows of the chain
  table, slide 6 the status today of each past top 100. Each picture is an element screenshot of the live site taken
  by `e2e/deck_charts.py` (`docs/images/deck-*.png`); `docs/deck.pdf` regenerated. No numbers changed.

## [1.1.48] - 2026-12-08

### Added

- A test that the list check keeps ADR 0048's "active first" rule: a better-ranked untracked or inactive coin with
  the same symbol does not replace the active one. `tests/test_portfolio.py` (10 tests); 525 tests.

## [1.1.47] - 2026-12-08

### Added

- List check (ADR 0048): `/semak/` (and `/ms/semak/`) takes up to 20 symbols or CoinMarketCap ids and shows, per
  line, the coin's CoinMarketCap status, its latest monthly rank and the "Coins like this one" rate its own page
  prints, matched in the browser from the static search index; 0 API calls. The list is kept in the address (`?q=`).
  The home hero links to it under the search examples. EN and MS text; `portfolio` block in the config.
- `tests/test_portfolio.py` (9 tests) and `e2e/portfolio.py`; 524 tests.

## [1.1.46] - 2026-12-08

### Changed

- README and README.ms: "Where it stands today" keeps the five strongest results (life table, survivorship bias, rank
  and age, year of entry, top 100 fate); the census, year-added shares, inactive against untracked, groups, same-year
  findings, symbols and fetch cost move to `docs/FINDINGS.md`. A screenshot of the "Coins like this one" card on the
  live Pepe page (`docs/images/coins-like-this.png`, `coins-like-this-ms.png`) sits under the title. No code change.

## [1.1.45] - 2026-12-08

### Added

- `docs/TEST-RESULTS.md`: the demo video v5 measures (85.4 s, −16.5 LUFS, −2.9 dBTP) and every number it shows,
  each with the live page it was read from. No code change.

## [1.1.44] - 2026-12-08

### Added

- Fate chart (ADR 0047): each bar on `/nasib/` carries a thin band, class `still-top`, for the share of that
  snapshot's top 100 still in today's top 100 (6 of 100 for 2014-07-01, 36 for 2021-01-01), with a legend entry.
  EN and MS text.
- `tests/test_bars_inner.py`; 515 tests.

## [1.1.43] - 2026-12-08

### Added

- Calibration chart (ADR 0046): `/jadual-hayat/` gets the section `id="calibration"` ("How good is this number?"),
  one dot per rank-band rate scored by the walk-forward test of ADR 0038, rate from earlier years against what
  happened, with the counts and a year-by-year table. The "Coins like this one" card links to it. EN and MS text.
- `tests/test_site_calibration.py`; 511 tests.

## [1.1.42] - 2026-12-08

### Added

- Price drawdown (ADR 0045): `aktuari/drawdown.py` reads each ranked asset's USD price from the stored monthly
  rankings inside `kira` (no API call) and splits the rank-band exit rate by how far the price stood below the
  asset's earlier monthly high (less than 50%, 50–89%, 90% or more; `drawdown` in the config). Only counts are kept in
  the life-table document. `/jadual-hayat/` gets the section `id="drawdown"`; the "Coins like this one" card on a
  static asset page gets one sentence with the asset's drawdown band and its cell. EN and MS text.
- `tests/test_drawdown.py`; the life-table fixture carries a seeded price walk for the part; 502 tests.

## [1.1.41] - 2026-12-08

### Changed

- The cohorts page (`/kohort/`) leads with the share active out of every listed status (active, inactive and
  untracked) by year added, primary tag and chain (ADR 0044). The model's `census` section gains `groups` for the tag
  and chain groups; no new API call. The census follows, and the inactive share charts come last, opening with one
  sentence on the inactive label era. Page title and lede in English and Malay name the active share first.
- `tests/test_site_active_share.py` and a census groups test in `tests/test_share.py`; 487 tests.

## [1.1.40] - 2026-12-08

### Changed

- README: the studio line under "Work with Sasa Teguh" is shorter.

## [1.1.39] - 2026-12-08

### Changed

- `docs/TEST-RESULTS.md` records the CI `demo` job result on release 1.1.38 (commit `723b068`): `demo: OK`, 18 s.

## [1.1.38] - 2026-12-08

### Added

- CI runs the offline demo: a `demo` job in `.github/workflows/ci.yml` runs `demo/run.sh --check` on every push
  (Docker on the runner, the pinned Python image, the sample fixture; no key and no call to CoinMarketCap).
  `docs/TEST-RESULTS.md` records the same check on release 1.1.37 from a clean copy: `/` and `/ms/` 200,
  `/api/bukti/24478` 200 with the recorded answer, 182 s including the first image pull.

## [1.1.37] - 2026-12-08

### Changed

- Home page first screen (ADR 0043): the headline runs the full width on desktop (3 lines at 1440 x 900, was 8)
  and at most 5 lines on an iPhone 13 (was 6–7), so the question, the search, the examples and the whole "Coins
  like this one" card fit the first screen on both, in English and Malay. The hero card leaves out the rank
  sentence and the bar note, which stay on the asset page; on phones it shows the rate and the "not a forecast"
  note without the bars.
- `e2e/hero.py` measures the headline lines and the bottom of the search, examples and card per browser and
  language; `tests/test_likethis.py` checks the compact home card; 482 tests.

## [1.1.36] - 2026-12-08

### Added

- Survivorship bias, measured (`aktuari/survivorship.py`, ADR 0042): `/jadual-hayat/` has a section
  `id="survivorship"` that counts the life table twice at 24 months with the same rules. Only the assets active
  on CoinMarketCap today: 999 per 1,000 still ranked (998–1,000; 7,736 assets, 5 left). Every asset, including
  those that left: 398 per 1,000 (393–404; 34,314 assets, 25,779 left), the life table's own number. Read from
  the stored rankings and the catalogue; no API call. The "Coins like this one" card links to the section.
- `tests/test_survivorship.py`: hand-counted fixture (survivors only 1,000 against 600 for every asset) and the
  section in both languages; 481 tests.

## [1.1.35] - 2026-12-08

### Changed

- A comment in the asset stylesheet is shorter, so the file stays within the 400-line limit per source file.
  No visible change.

## [1.1.34] - 2026-12-08

### Fixed

- The "Coins like this one" card on asset pages ends at its text width on desktop instead of the page width, so
  its border no longer leaves an empty band on the right; the whole card fits the first screen at 1440×900.

## [1.1.33] - 2026-12-08

### Added

- "Coins like this one" card (`aktuari/site/likethis.py`, ADR 0041), the first block after the title on every asset
  page (static and `/aset/?id=`): the share of assets at the same rank band and age that left the ranking within
  12 months, how many different assets that is and its 95% interval, two reference bars on the same scale (the top
  100, or for a top 100 asset the lowest band, at the same age; any rank ranked as long), and "A base rate from
  past rankings, not a forecast." Pepe: 1.0% (322 assets, 0.3–2.8%) against 39% for #5,001 or lower and 27% at any
  rank; OFFICIAL TRUMP: 9.6%. An asset without a rate gets the reason and its year-added line.
- The home page hero shows the card for `home.example_id` (Pepe) under the search examples.
- Search results of assets ranked in the latest month show the same rate.
- `e2e/likethis.py` checks the card in Chromium 1440 and WebKit (iPhone 13, 320 px), English and Malay.

### Changed

- The rank-band sentence moved from the rank section into the card, so one asset page no longer prints the
  age-only and the rank-and-age rate without saying which applies. The year-added strip moved below the rank
  section. `make check` runs 471 tests.

## [1.1.32] - 2026-12-08

### Added

- `docs/decisions/0040-search-order-by-latest-rank.md` records the 1.1.30 search order (exact match, then the
  latest monthly rank, then prefixes and id), the result label, and how to roll it back. The 1.1.30 entry and
  `aktuari/site/search_index.py` cite it.

## [1.1.31] - 2026-12-08

### Fixed

- The deck (`docs/deck.pdf`, `deck/index.html`) gives the current test count: `make check` runs 462 tests, as in
  the README and `docs/TEST-RESULTS.md`.

## [1.1.30] - 2026-12-08

### Changed

- Search lists an exact symbol or name match first, then active assets by their latest monthly rank (unranked
  last), then symbol prefixes, name prefixes and id. Typing "pepe" now finds Pepe (rank #43 in 2026-12) first
  instead of the oldest of the many tokens with the symbol PEPE; "sol" finds Solana, "trump" OFFICIAL TRUMP and
  "luna" Terra (ADR 0040).
- Each search result shows "rank #43 (2026-12)" when the asset is in the latest monthly ranking, else "id 24478";
  the bare "#<id>" that read like a rank is gone. The search index carries the latest rank and its month.
- `make check` runs 462 tests (the order is tested under Node on a frozen fixture, with a date-order sabotage).

## [1.1.29] - 2026-12-08

### Changed

- README, README.ms and FEEDBACK.md quote the 7 December 2026 snapshot that the live site and the demo video show
  (39,422 listed: 7,754 active, 1,751 inactive, 29,917 untracked); the test table gives the 7 December refresh and
  the recount of that snapshot. `docs/TEST-RESULTS.md` lists every quoted number with its source.
- README and README.ms add the rank-and-age result: of assets ranked #1–#100 in their first year in the ranking,
  4.8% left it within 12 months; #5,001 or lower, 57%; 20 of 148 yearly rates inside the walk-forward band.
- The home page device frames are new screenshots of FTX Token's asset page: the months-ranked count matches the
  page (88, not 89) and the rank-and-age sentence is in the frame.
- The README screenshots and the deck show the current home page (search, one-click examples, FTX Token frames).

## [1.1.28] - 2026-12-08

### Changed

- README and README.ms give the current test count: `make check` runs 457 tests, OK.

## [1.1.27] - 2026-12-08

### Fixed

- The rank labels in the `#rank-bands` table on the life table page no longer break inside a rank on phones (WebKit
  broke `#1,001–#2,500` after `#` or `,`): each end of a range is kept whole, so a label breaks only at the dash or a
  space. Checked in WebKit at iPhone 13 and 320 px wide, in English and Malay.
- A test now pins an asset's age at the band edge (24 monthly snapshots = 23 months ranked, 25 = 24 months).

## [1.1.26] - 2026-12-08

### Added

- The life table page has a new section, "Leaving the ranking within 12 months, by rank and age" (`#rank-bands`,
  ADR 0039): the ADR 0038 table with each cell's 95% interval, and the walk-forward test in one sentence (20 of 148
  yearly rates inside the forecast's interval; most came in lower).
- Asset pages of assets ranked now add one sentence from the cell of their rank today and their months in the
  ranking, for example FTX Token: of assets ranked #101–#500 that had been ranked for 48 months or more, 1.2% left
  the ranking within the next 12 months (95% interval 0.5–2.6%). The client asset page writes the same sentence.

## [1.1.25] - 2026-12-08

### Added

- `aktuari/rank_hazard.py` (ADR 0038): from the stored monthly rankings, the share of assets that left the ranking
  within the next 12 months, by rank band and by months in the ranking, with a 95% Wilson interval over different
  assets, and a walk-forward test per year (20 of 148 rates inside the forecast's band). Bands in config
  `rank_hazard`. No page change yet; numbers in `docs/TEST-RESULTS.md`, "Rank-band hazard".

## [1.1.24] - 2026-12-08

### Changed

- Findings no longer pair a group with "No listed tag": 89.5% of active assets carry one of the 12 listed tags,
  against 33.0% of untracked and 1.8% of inactive ones, so such a pair measured tracking (ADR 0037). The rule is
  `findings.exclude_groups` in config, and the recount applies it too.
- The findings page opens with the life-table chain findings and the fate finding, then the chain pairs within one
  year, then a new section "Tags mostly mark tracked assets" with the tag coverage by status and year added and the
  tag pairs that still pass the rule. The home page shows the 2021 life-table finding, then the 2022 one and the fate
  finding.
- FEEDBACK.md: "Tags mostly mark tracked assets" under "Where it got in the way".

## [1.1.23] - 2026-12-08

### Fixed

- Asset pages of assets ranked now counted both the first and the latest month: FTX Token, first ranked 2019-08, read
  "ranked now, 89 months later"; it is 88 calendar months to 2026-12. The line, its entry-year comparison and the
  chance of leaving the ranking now use the months since the first ranking, on static and client pages alike. The
  life table itself is unchanged.
- README and FEEDBACK no longer say Aktuari reports the inactive share "instead of a lifetime": it measures time in the
  monthly ranking (the life table) and reports the inactive share by group on one date.

## [1.1.22] - 2026-12-08

### Added

- One-click examples under the home page search: BitConnect, FTX Token, Terra Classic and the symbol PEPE with the
  number of listed assets that share it. The list lives in `config/aktuari.json` (`home.examples`); names and counts
  come from the catalogue when the site is built.

### Changed

- The home page device frames now show the FTX Token page at its monthly rank chart, from its highest rank to the
  latest month, in place of a cohort page. Shot paths may carry a `#anchor`.

## [1.1.21] - 2026-12-08

### Added

- `/aset/<id>/` for an asset with no static page now redirects (302) to the page that answers for every id,
  `/aset/?id=<id>`, in the same language (ADR 0036).
- Addresses with no page get the site's own not-found page with status 404, in English or Malay: the snapshot date,
  the search box and links to the main pages, kept out of search indexes. It replaces the bare server error page.
- An id that is not in the snapshot now says so with the snapshot date and opens the search box.

## [1.1.20] - 2026-12-07

### Changed

- The demo video links point to the 80-second cut (v4) that shows the life table, since replaced by the 85-second v5 cut: README
  and README.ms.md headers and required-items table, the home page check ("Watch the 80-second demo", config
  `demo_video`) and the deck's last slide (`docs/deck.pdf` rebuilt). The README test count is the current 422.

## [1.1.19] - 2026-12-07

### Added

- The home page check opens with a link to the demo video, "Watch the 99-second demo", in English and Malay. The
  link and the length come from the new `demo_video` key in `config/aktuari.json`; with no url the step is not shown.

## [1.1.18] - 2026-12-07

### Added

- A 10-slide judge deck, `docs/deck.pdf`, generated from `deck/kandungan.json` with the site's own colours and fonts
  (`deck/theme.css`); every number on a slide is checked against README.md, `docs/TEST-RESULTS.md` or FEEDBACK.md.
  The README header links it next to the demo video.

## [1.1.17] - 2026-12-07

### Documentation

- The time span of the release 1.1.15 live-site record in `docs/TEST-RESULTS.md` is the measured 21:00–21:10 UTC.

## [1.1.16] - 2026-12-07

### Documentation

- `docs/TEST-RESULTS.md` records release 1.1.15 on the live site.

## [1.1.15] - 2026-12-07

### Changed

- A count of the whole catalogue by listing status (the home page opening, census caption and live tally, and the
  census on `/kohort/`) now links to the `/v1/cryptocurrency/map` calls on the receipts page, since those counts come
  from the map responses alone. Numbers that combine the map and `/v2/cryptocurrency/info` keep linking to
  "Where the numbers come from", which now lists each endpoint behind the numbers with a link to its calls.

## [1.1.14] - 2026-12-07

### Documentation

- The time span of the release 1.1.12 live-site record in `docs/TEST-RESULTS.md` is the measured 20:40–20:45 UTC.

## [1.1.13] - 2026-12-07

### Documentation

- `docs/TEST-RESULTS.md` records release 1.1.12 on the live site: the recount of the 7 December snapshot now finds
  0 differences, and the life table recount still matches.

## [1.1.12] - 2026-12-07

### Fixed

- A finding's gap in points is taken from the counts, not from the two shares after rounding them to 6 decimals.
  The recount of the 7 December snapshot found one gap stored as 10.08 that the counts put at 10.09; the site shows
  10.1 either way. Two regression tests; the README's test count is the measured 417.

## [1.1.11] - 2026-12-07

### Documentation

- `docs/TEST-RESULTS.md` records demo video v4 (80 s): every number it shows or says, with its page on the live site,
  and the loudness, length and transcript measured on the final file. The README's test count is the measured 415.

## [1.1.10] - 2026-12-07

### Added

- The life table page tests its own base rate: for each entry year from 2016 to 2024, the share still ranked two
  years later is forecast only from the years before it (each watched up to the month before), then compared with
  what happened, with Brier scores against today's overall rate and each year's own rate (ADR 0035). The result is
  printed as measured: the earlier rate missed its 95% band in all nine years. No new API call.

## [1.1.9] - 2026-12-07

### Changed

- Asset pages carry one rank chart instead of a wide and a narrow copy: the viewBox scales with the column and the
  text size steps with the screen width, and the line is written in whole units with relative steps. The rank
  numbers sit on their gridlines. This keeps the built site within 20% of its size before the rank chart (ADR 0034).

## [1.1.8] - 2026-12-07

### Added

- Every asset page draws the asset's monthly rank on CoinMarketCap since it was first ranked, on one shared timeline
  from May 2013 with the rank on a log scale (#1 at the top); months it was missing are gaps. Under the heading: its
  highest rank and month, and its rank in the latest monthly ranking or its last ranked month. For an asset ranked
  now, the share of assets ranked as long that left the ranking within the next 12 months, with its 95% interval,
  from the life table's own curve (ADR 0034). Read from the stored monthly rankings; no new API call.

## [1.1.7] - 2026-12-07

### Fixed

- The browser search journey follows the first result to either kind of asset page: the static page, or the client
  page (`/aset/?id=`) of an asset without one (ADR 0030). With the live data of 7 December the first PEPE result is
  such an asset, and the journey had failed on all six runs.

## [1.1.6] - 2026-12-07

### Changed

- Home page: the search now sits right under the headline, inside the first screen on a 1440×900 desktop and on an
  iPhone 13, with a label that says who it is for and what it answers. Two life-table findings in plain sentences
  open the life-table band: entrants of 2023 against 2018 at two years, and how few of the once-ranked assets that
  are not active today a query for inactive assets finds. Every number links to the ranking calls.
- The life-table chart draws the two compared entry years in full ink with the year at the end of each line.
- Home and asset pages say "percentage inactive", "not counted in any percentage" and "the range the true value falls
  in with 95% confidence"; the home finding cards leave the test statistics to the findings page (ADR 0033).

### Added

- A glossary of the site's terms at the top of the method page (`#m-words`), in English and Malay.

## [1.1.5] - 2026-12-07

### Changed

- The live CoinMarketCap call on asset pages stays on after submissions close. Measured on 7 December, the month had
  used 9,856 credits, which leaves about 3,800 of the Basic month at close; the old floor of 7,000 remaining credits
  would have refused every live call during judging. The floor is now 1,000 and the Basic daily refresh budget 25
  credits, sized by `aktuari.proof.basic_refresh_need` and checked by a test (ADR 0032, which supersedes ADR 0027).

### Added

- `tools/measure_floor.py`: the month's credits from `/v1/key/info` (receipted, 0 credits), the ids a Basic refresh
  would want from the stored `map` bodies, and the floor arithmetic.

## [1.1.4] - 2026-12-07

### Changed

- README: one measured line under the title (of every 1,000 assets that entered the monthly ranking since 2013, 398
  were still ranked two years later; 256 for the 2023 entrants), and "For judges: check it in 60 seconds" now comes
  before "Where it stands today". The Malay README gets the same line and a short 60-second check.

### Removed

- The README section on the tools used to build the project, its Malay counterpart and the separate file it linked.

## [1.1.3] - 2026-12-07

### Added

- The receipts page has a "Life table" section (`/resit/#rankings`): the number of `listings/historical` calls the life
  table was read from and their credits, counted from the stored receipts, and every one of those calls (ranking date,
  `start`, `limit`, HTTP status, credits, SHA-256) in a folded compact table. The same calls are in
  `data/rankings-receipts.csv`, with the columns of `receipts.csv`.

### Changed

- Every number on the life table page, the life table headline on the home page and the ranking lines on asset pages
  link to that section instead of the general "Where the numbers come from" note.

## [1.1.2] - 2026-12-07

### Fixed

- The reply shown by "Show the live CoinMarketCap call" on asset pages (static and `/aset/?id=`) keeps to the reading
  column and wraps long lines (the curl line, hashes) instead of running past the text and scrolling sideways. The
  browser checks now fail when that block scrolls sideways or runs wider than the paragraph above it.

## [1.1.1] - 2026-12-06

### Changed

- The `ci` GitHub Actions workflow runs again on every push to `main` and pull request, and can be started by hand
  (`workflow_dispatch`). The same gate (`scripts/gerbang-ujian.sh`) passed from a clean checkout before it was switched
  back on.

## [1.1.0] - 2026-12-06

### Added

- Census: every listed asset counted as active, inactive or untracked, by the year CoinMarketCap added it, with 95%
  Wilson intervals; it opens the home page and the cohorts page.
- Monthly rankings: `listings/historical` on the first day of every month from 2013-05-01 to 2026-12-01, read to the
  last page with `start` and stored apart from the main store, under a credit cap in `config/aktuari.json` (ADR 0028).
- Life table of time in the monthly ranking: still ranked per 1,000 by year of entry with Greenwood log-log
  intervals, chain comparisons within one entry year by log-rank, and a line on each asset page (`/jadual-hayat/`,
  ADR 0031); `tools/recompute_lifetable.py` recounts it from the raw pages.
- Findings inside one year added, by chain or tag (ADR 0029), a symbols page counting assets that share a symbol,
  and a separate group for listings named "(Derivatives)" with no platform.
- A page for every asset, untracked ones included, rendered in the browser from the search index for assets without
  a static page.
- After the event closes, the live site keeps running on the Basic plan: a refused live call is answered from the
  stored receipt, labelled cached.

### Changed

- The home page headline is the life table; the census, the symbols count and the findings follow.
- The receipts page lists the newest calls per endpoint; every call stays in `/data/receipts.csv`.
- README, FEEDBACK.md and the page descriptions quote the snapshot of 6 December 2026.

## [1.0.0] - 2026-12-03

First release, entered in Build with CMC: API Hackathon Round 2.

### Added

- CoinMarketCap API client on the Python standard library: keyed or keyless, paced, retry with back-off on 429 and
  5xx, one receipt per HTTP response (endpoint, parameters without the key, time, status, `credit_count`, SHA-256).
- Kaplan–Meier with Greenwood log-log 95% bands, median with interval, and log-rank for two or more groups, checked
  against a `lifelines` reference fixture.
- Groups by quarter of birth, tag and chain; findings chosen by fixed rules; the fate of each year's top 100.
- Static site in English and Malay: home, cohorts, fate table, findings, method, receipts, API feedback, search and one
  page per asset, with SVG charts drawn on the server and CSV downloads of derived statistics.
- `aktuari layan`: serves the site and `/api/bukti/<id>`, a rate-limited, cached live call to
  `/v2/cryptocurrency/info`.
- `demo/run.sh`: the whole site from sample data in Docker, no key needed.
- Deploy to https://aktuari.sasateguh.com with rollback, a daily refresh and an uptime check.
- `FEEDBACK.md`: notes on the CoinMarketCap API with a `curl` for each issue and the receipt of each response it
  cites; the site's API feedback page shows the same file.
- README for judges, contributing guide, code of conduct, security policy, issue and pull request templates.

### Changed

- The web container's health check runs every 120 s instead of 30 s, every 2 s during start-up, and the image
  carries precompiled standard-library bytecode so each check is cheaper (decision 0024).
- `deploy/cron.sh install|remove` edit the crontab through the host's locked tools `cron-buang-tag` and
  `cron-tambah-baris` (folder `AKTUARI_CRON_TOOLS` in `deploy/hos.env`) instead of `crontab -l | grep -v | crontab -`:
  a failed read no longer installs an empty crontab, and lines that are already right are not rewritten.
- README: "Where it stands today" carries the numbers of the 2 December 2026 snapshot with their date, and the
  judges' 60-second check is titled for judges.
