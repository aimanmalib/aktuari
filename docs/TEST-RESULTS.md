# Test results

Measured numbers only, including the ones below target. Each section names the command that produced it.

## "For judges" on the home page (release 1.1.58, 2026-12-09, 16:30–17:30 UTC, ADR 0053)

| Check | Result |
|---|---|
| `make check` (offline) | 553 tests, OK |
| `tests/test_site_home.py` | 23 tests OK, 2 new: `id="for-judges"` with one new-tab link per `site.for_judges` entry (deck PDF included) in EN and MS; no row when the list is empty or not https |
| Deploy `44b1735-202612091636`, then the live site rebuilt from the stored data | 19,198 pages |
| `e2e/judges.py` on the live site | 6 of 6 checks pass (Chromium 1440, WebKit iPhone 13, WebKit 320 px; EN and MS), no console errors |
| `meta-awam` on https://aktuari.sasateguh.com/ | LULUS (og:image 110 KB) |
| `e2e/judges.py` on a fixture build | 6 of 6 checks pass (Chromium 1440, WebKit iPhone 13, WebKit 320 px; EN and MS): deck link present, all links open in a new tab and stay inside the section, no page overflow, no console errors |

## The 4.8 % under the rank-band table is a share of months (release 1.1.57, 2026-12-09, 16:10–16:30 UTC, ADR 0052)

| Check | Result |
|---|---|
| Live text, `/jadual-hayat/` | "211 of the 4,379 months that 917 coins spent ranked #1–#100 while 0–11 months into their ranked life were followed by leaving the ranking within 12 months: the 4.8% in the first cell of the rank-band table. 125 of those 917 coins left at least once" (211 / 4,379 = 4.82 %); the link points to `#rank-bands` on the same page |
| Live text, `/ms/jadual-hayat/` | the same counts: 211 of 4,379 months, 917 coins, 4.8 %, 125 coins |
| `tests/test_top100_exits.py` | 9 tests OK; with the 1.1.56 locale text restored, 4 fail |
| Deploy `8e20646-202612091610`, then the live site rebuilt from the stored data | 19,198 pages |
| `e2e/exits.py` on the live site | 6 of 6 checks pass (Chromium 1440, WebKit iPhone 13, WebKit 320 px; EN and MS): 125 rows = the count in the summary, 121 links, no page overflow, no console errors |
| `meta-awam` on https://aktuari.sasateguh.com/ | LULUS (og:image 110 KB) |

## The coins behind the first rank-band cell (release 1.1.56, 2026-12-09, 13:00–14:30 UTC, ADR 0052)

Built from the stored monthly rankings (no API call), the same walk and cell as the rank-band rate (#1–#100, 0–11
ranked months, 4.8 %).

| Check | Result |
|---|---|
| Coins listed on the host data | 125 of the 917 coins in the cell; 121 in the catalogue (linked), 4 ids from 2013 rankings only (named by id) |
| When they were first ranked | 2013: 12, 2014: 61, 2015: 27, 2016: 9, 2017: 7, 2018: 1, 2019: 5, 2020: 2, 2024: 1 |
| Best rank before leaving | 14 of 125 reached #20 or better; the best was The DAO at #5 (2016-06 to 2016-12) |
| Ranked again after leaving | 20 of 125 |
| `tests/test_top100_exits.py` | 8 tests OK; with the exit check removed 5 fail, with the age band check removed 2 fail |
| `e2e/exits.py` on a build from the host data (124-asset catalogue) | 6 of 6 checks pass (Chromium 1440, WebKit iPhone 13, WebKit 320 px; EN and MS): closed until tapped, 125 rows = the count in the summary, 121 links, no page overflow, no console errors |
| `make check` on the host | 550 tests, OK |
| Deploy `cece588-202612091355`, then the live site rebuilt from the stored data | 19,198 pages; `/jadual-hayat/` and `/ms/jadual-hayat/` hold `id="top100-exits"` with 125 rows and 121 links to asset pages |
| `e2e/exits.py` on the live site | 6 of 6 checks pass (Chromium 1440, WebKit iPhone 13, WebKit 320 px; EN and MS): 125 rows = the count in the summary, 121 links, no page overflow, no console errors |
| `meta-awam` on https://aktuari.sasateguh.com/ | LULUS (og:image 110 KB) |

## Where they were 12 months later (release 1.1.55, 2026-12-09, 12:20–13:30 UTC, ADR 0051)

Built from the stored monthly rankings (164 dates, 243 pages; no API call). One row per rank band, all ages together;
shares count months (observations), so each row adds up to 100 %.

| Rank band | Left the ranking | Lower band | Same band | Higher band | Different assets |
|---|---|---|---|---|---|
| #1–#100 | 2.2 % | 38.1 % | 59.8 % | – | 1,043 |
| #101–#500 | 9.0 % | 38.4 % | 49.0 % | 3.6 % | 3,942 |
| #501–#1,000 | 9.5 % | 52.4 % | 31.8 % | 6.2 % | 5,189 |
| #1,001–#2,500 | 17.9 % | 23.6 % | 53.8 % | 4.7 % | 8,457 |
| #2,501–#5,000 | 22.7 % | 36.6 % | 32.6 % | 8.1 % | 19,878 |
| #5,001 or lower | 49.1 % | – | 45.5 % | 5.4 % | 23,117 |

New top-100 entrants (ranked 0–11 months, 917 different assets): 4.8 % left the ranking within 12 months, 50.1 % were
ranked below #100, 45.1 % still in the top 100.

| Check | Result |
|---|---|
| "Left" share against the rank-band rate (ADR 0038), all 24 cells, live store | largest difference 2.8e-17 |
| `tools/recompute_outcomes.py` on the host copy of the store | 243 bodies match their receipts; 120 counts compared; 0 differences |
| `tests/test_rank_outcomes.py` | 11 tests OK; with the end rank read from snapshot t+12 only (ignoring the exit rule), 2 fail |
| `e2e/likethis.py` on a build from the host data, `/aset/24478/ /aset/1/ /aset/?id=1 /` | 24 of 24 checks pass (Chromium 1440, WebKit iPhone 13, WebKit 320 px; EN and MS): bar parts fill 100 % of the track, 3 key items, no overflow, no console errors |
| `#rank-outcomes` table, same build | 6 rows; no page overflow at 1440, 390 and 320 px (the table scrolls in its own region on phones) |
| `make check` on the host | 542 tests, OK |
| Deploy `0bf563d-202612091239`, then the live site rebuilt from the stored data | 19,198 pages; `/jadual-hayat/` holds `id="rank-outcomes"` (EN and MS), `/aset/24478/` holds `class="like-outcomes"` |
| `e2e/likethis.py` on the live site, same four paths | 24 of 24 checks pass, bar parts fill 100 % of the track, no overflow, no console errors |
| `#rank-outcomes` on the live site (Chromium 1440, WebKit iPhone 13, WebKit 320 px; EN and MS) | 6 rows in every run, no page overflow |
| `tools/recompute_outcomes.py` against the rebuilt live table | 243 bodies match their receipts; 120 counts compared; 0 differences |
| `meta-awam` on https://aktuari.sasateguh.com/ | LULUS (og:image 110 KB) |

## List check bars on an absolute scale (release 1.1.54, 2026-12-09, 12:00–12:25 UTC, ADR 0050)

| Check | Result |
|---|---|
| `tests/test_portfolio.py` `test_bar_width_is_absolute` (`barWidth` under Node) | OK; with the old list-relative formula put back, 4 of 5 cases fail |
| `make check` on the host | 531 tests, OK |
| `e2e/portfolio.py` on the live site, `BTC=1+ TRUMP=35336+ PEPE=24478+ ETH=1027+ NOPEXYZ=-` | 10 of 10 runs pass (Chromium 1440; WebKit iPhone 13 light and dark; WebKit 320 px light and dark; EN and MS), no overflow, no console errors |
| Bar width as a share of its track, every run | TRUMP 9.6 (rate 9.6 %), PEPE 1.5 (rate 1.0 %, sliver floor), BTC 1.5 (0.7 %), ETH 1.5 (0.7 %); before this release TRUMP filled 100 % |

## One demo video on every surface (release 1.1.53, 2026-12-09, 11:45–12:05 UTC)

| Check | Result |
| --- | --- |
| `git grep` for the v4 video id on release 1.1.53 | 0 lines |
| Live `/` and `/ms/` after the data rebuild (19,198 pages) | v5 link present, v4 link absent; "Watch the 85-second demo" / "85 saat" |
| Live meta description and `og:description` | the new 137-character text (EN) and its Malay equivalent |
| `meta-awam` on https://aktuari.sasateguh.com/ | LULUS (og:image 110 KB) |
| Deck regenerated (`docs/deck.pdf`, 10 slides) | theme from the four project stylesheets; last slide links the v5 cut |
| `make check` on the host | 531 tests, OK |

## Demo video (v5, 2026-12-08, live site captured 18:16–18:17 UTC, monthly rankings 2013-05..2026-12)

Built like v4 (browser captures of the live site, Hyperframes, narration, burned-in English captions) on a new
storyboard: the life table and two entry years, "TRUMP" typed one letter at a time on a phone (WebKit, iPhone 13)
with the "Coins like this one" card, the same card for Pepe, the rank-and-age table with its calibration plot, the two
status labels, BitConnect on a phone, and a number followed to its receipt and a live call shown large enough to read.
Desktop captures: Chromium 1920 × 1080 at device scale 2, reduced motion; 0 console errors; the phone page is 390 px
wide with no sideways scroll. Every number shown or spoken:

| On screen | Value | Source |
|---|---|---|
| Life table | of every 1,000 assets that entered the monthly ranking, 398 still ranked 2 years later (95% CI 393–404) | `/jadual-hayat/` heading |
| Two entry years | 2018: 760 per 1,000 at 2 years; 2023: 256 | home page, life section |
| Search "TRUMP", phone | first of 174 results: OFFICIAL TRUMP, rank #105 (2026-12), 9.6% left within 12 months at this rank and age | `/cari/`, as captured |
| OFFICIAL TRUMP (id 35336) | rank #101–#500, ranked 22 months; 9.6% of 1,982 assets of that rank and age left within 12 months (95% interval 8.4–11%) | `/aset/35336/` card |
| Pepe (id 24478) | rank #1–#100, 24–47 months; 1.0% of 322 assets left within 12 months (0.3–2.8%) | `/aset/24478/` card |
| Rank and age | first year in the ranking: #1–#100 4.8%, #5,001 or lower 57% | `/jadual-hayat/` rank-band table |
| Calibration | 148 yearly rates, 2015–2025: 20 inside the earlier rate's 95% interval, 117 lower, 11 higher | `/jadual-hayat/` calibration plot |
| Status labels | 26,268 assets once ranked and not active today: 24,680 untracked, 1,588 inactive | home page, life section |
| BitConnect (id 1513), phone | highest rank #7 in 2017-11; last ranked #671 in 2018-08; untracked today | `/aset/?id=1513`, as captured |
| Live call for id 35336 | HTTP 200, `credit_count` 1, `/v2/cryptocurrency/info`, source `live`, fetched 2026-12-08T18:16:53Z; the request shows `$CMC_API_KEY`, never the key | the asset page's proof button, as captured |

Measured on the final file (1920 × 1080, H.264 + AAC):

| Measure | Value |
|---|---|
| Length | 85.4 s video, 85.4 s audio; storyboard limit 90 s |
| Loudness | −16.5 LUFS integrated, true peak −2.9 dBTP; before the loudness pass −15.2 LUFS, −1.6 dBTP |
| Captions | 34 burned-in caption groups (the end card is on screen as text) and a matching `.srt` of 37 entries |
| End card | name, address, event and track, music credit (Sascha Ende, CC BY 4.0), data note |
| Render | 3 min 53 s in a remote sandbox; loudness pass on the build host |

## README numbers at release 4 (snapshot 2026-12-07T19:00:55Z; release 1.1.29, 2026-12-08)

The nightly refresh of 7 December 2026 (19:00 UTC cron, image `d58b958`) on the live server, the snapshot the live
site and the v4 demo video show. Source: the live `model.json` (`census`, `share`, `year_findings`, `symbols`,
`fate`), `lifetable.json`, `catalogue.json`, the refresh log and the live pages. README "Where it stands today",
README.ms, FEEDBACK.md and the test table quote these numbers. 0 API calls.

| Measure | Value |
|---|---|
| Refresh | first call 19:00:54 UTC, new site live 19:16:34 UTC: 16 min; 19,194 pages |
| Calls and credits | 407 calls, 396 credits (`/v1/key/info` used today 18 → 414) |
| `map` | active 7,754 · inactive 1,751 · untracked 29,917 = 39,422 ids |
| Census, active out of all listed | 7,754 of 39,422 = 19.7 % (95 % Wilson interval 19.3–20.1 %) |
| By year added | 2014–2023: 7.4 % to 17.3 % active; 2021: 910 of 7,963 (11.4 %); 2026: 1,800 of 3,544 (50.8 %) |
| Era split | 1,620 of 1,751 inactive added before 2019; 28,485 of 29,917 untracked added in 2019 or later |
| Inactive share, active + inactive | 1,751 of 9,505 = 18.4 % (95 % Wilson interval 17.7–19.2 %) |
| Groups with a share (n ≥ 100) | 32 of 56 quarters, 9 of 12 tags, 10 of 11 chains |
| Findings in one year added (ADR 0029, ADR 0037) | 3; 2022 Ethereum 14.0 % (167 of 1,189) vs no token platform 4.0 % (20 of 505) |
| Life table (`lifetable.json` `all`) | 398 per 1,000 still ranked at 2 years (393–404); 34,314 on the curve; median 18 months; 2018 entries 760, 2023 entries 256 |
| Life table chain findings | 2021 Ethereum 473 vs BNB 278 per 1,000 at 2 years; 2022 410 vs 228; log-rank p < 0.0001 |
| Rank and age (`/jadual-hayat/#rank-bands`, ADR 0038) | #1–#100, ranked 0–11 months: 4.8 % (3.6–6.4); #5,001 or lower, 0–11 months: 57 %; walk-forward 20 of 148 inside, 117 lower, 11 higher |
| Untracked, ever ranked | 24,680 of 29,917 in a monthly ranking at least once, 5,237 never |
| Symbols | 18,366 of 39,422 share a symbol; 5,833 shared symbols; 1,820 of 7,754 active share one with another active asset; `BTC` 14 assets, 9 active; `PEPE` 33, 15 active, 18 untracked |
| "(Derivatives)" listings with no platform | 333: 327 added in 2026, 6 in 2025; 314 active |
| Fate table | top 100 of 2014-07-01: 30 active, 47 inactive, 21 untracked, 2 no longer listed, 6 still in the top 100; top 100 of 2020-01-01: 75 active, 0 inactive, 25 untracked |
| Recount (`tools/recompute.py`, release 1.1.24 section above) | 6,358 of 6,358 bodies match their receipts; 1,861 numbers, 0 differences |

## Offline demo on release 1.1.37 (2026-12-08, clean copy, Docker in a fresh Ubuntu 24.04 VM)

Command: `bash demo/run.sh --check` in a clean copy from `git archive HEAD` (commit `a26a017`, release 1.1.37), no
`CMC_API_KEY`, on a fresh Ubuntu 24.04 virtual machine with Docker and an empty image cache. From release 1.1.38 the
same command runs as the `demo` job of the CI workflow on every push.

| Check | Result |
|---|---|
| `/` and `/ms/` | HTTP 200, 200 (site built in the container from the sample fixture) |
| `/api/bukti/24478` | HTTP 200, `"source": "cached"`, `"reason": "recorded"` |
| `--check` | `demo: OK`, exit 0 |
| Wall time, including the first pull of the pinned `python:3.12-slim` image | 182 s |
| Calls to CoinMarketCap | 0 |
| CI `demo` job on commit `723b068` (release 1.1.38), 2026-12-08 16:20 UTC: `bash demo/run.sh --check` | success, `demo: OK`, 18 s |

## Assets ranked since the first monthly ranking (release 1.1.52, 2026-12-09, ADR 0049)

Stored monthly rankings 2013-05..2026-12 (no API call). The first ranking holds 7 assets; 6 are in the latest ranking
and before this release had no rate on their card, in search or on `/semak/`. Each now reads the cell of its rank band
today at its least age, 163 months, which is the last age band (48 months or more); all 6 cells have a number:

| Asset | Rank 2026-12 | Rate (left the ranking within 12 months) |
|---|---|---|
| BTC (id 1) | #1 | 0.7% (130 different assets in the cell) |
| LTC (id 2) | #21 | 0.7% (same cell) |
| NMC, PPC, TRC, NVC (ids 3, 5, 4, 6) | #985, #1,055, #5,395, #5,397 | their own band's cell at 48 months or more |
| DVC (id 7) | not ranked | no rate, not in the latest ranking |

The rank-band table is the same with and without first-ranking assets (`tests/test_first_ranking.py`, 5 tests; with the
first-ranking check put back in `likethis.reason`, 2 of them fail). `make check`: 530 tests, OK.

## List check /semak/ (release 1.1.47, 2026-12-08, ADR 0048)

`/semak/` matches up to 20 symbols or CoinMarketCap ids in the browser against the static search index and prints,
per line, the CoinMarketCap status, the latest monthly rank and the rate the coin's "Coins like this one" card prints.
0 API calls. Preview built from the live model and life table (2026-12-08) with a catalogue cut to nine symbols;
entries `BTC, ETH, PEPE, TRUMP, LUNA, 1027, NOPEXYZ`:

| Entry | Matched | Latest rank | Left within 12 months, coins like it |
|---|---|---|---|
| BTC | Bitcoin (id 1) | #1 (2026-12) | no rate: ranked in the first monthly ranking |
| ETH | Ethereum (id 1027) | #2 (2026-12) | 0.7% |
| PEPE | Pepe (id 24478) | #43 (2026-12) | 1.0% |
| TRUMP | OFFICIAL TRUMP (id 35336) | #105 (2026-12) | 9.6% |
| LUNA | Terra (id 20314) | #638 (2026-12) | 6.1% |
| 1027 | Ethereum, by id | #2 (2026-12) | 0.7% |
| NOPEXYZ | not found | | |

`tests/test_portfolio.py`: 10 tests (page and setup in EN and MS, example list from config, index rank fields, home
link, no page without the life table, no advice words, and `pick` run under Node on the frozen search-order rows, plus a better-ranked untracked or inactive PEPE that must not beat the active Pepe).
`make check`: 525 tests, OK. `e2e/portfolio.py` on the preview: 10 of 10 runs OK (Chromium 1440 light; WebKit
iPhone 13 and WebKit 320 px, light and dark; EN and MS): every line links to the expected id, the list is kept in the
address, no horizontal overflow, no console error.

## Fate chart: still in today's top 100 (release 1.1.44, 2026-12-08, ADR 0047)

`/nasib/` built from the live model (`state/data/model.json`, 37 snapshots): every bar carries a `still-top` band,
37 per chart shape. The bands match the table column, read from the same `still_top` counts:

| Snapshot | Still in today's top 100 |
|---|---|
| 2014-07-01 | 6 of 100 |
| 2021-01-01 | 36 of 100 |

`tests/test_bars_inner.py`: 3 tests (band width = share still on top, band inside the active segment, no band without
the option) and one page test in `tests/test_site.py` (two bands per marked row, one legend entry, EN and MS); on the
code before this release the new tests fail. `make check`: 515 tests, OK. Browser check of the preview: no horizontal
overflow and no console error on Chromium 1440, WebKit iPhone 13 and WebKit 320 px, EN and MS, light and dark.

## Calibration of the rank-band rates (release 1.1.43, 2026-12-08, ADR 0046)

`/jadual-hayat/#calibration` draws the rank-band walk-forward test (ADR 0038) as one dot per scored rate: the rate
from earlier years across, what happened up, the diagonal as "the earlier rate was exact". Read from the stored
rankings, 0 API calls. Preview built from the live life table (2026-12-08):

| Scored yearly rates (2015–2025) | Inside the earlier rate's 95% interval | Lower | Higher |
|---|---|---|---|
| 148 | 20 | 117 | 11 |

The "most years fewer left" sentence appears only when more than half the scored rates came in lower.
`tests/test_site_calibration.py`: 9 tests (one dot per scored rate, side counts from the test, EN and MS text, the
year table adds up, card link except on the home hero, nothing without monthly ranks, dot position); with the axes
swapped (outcome across, earlier rate up) the suite fails. `make check`: 511 tests, OK. Browser check of the preview:
no horizontal overflow and no console error on Chromium 1440, WebKit iPhone 13 and WebKit 320 px, EN and MS, with the
year table open.

## Price drawdown and leaving the ranking (release 1.1.42, 2026-12-08, ADR 0045)

Command: `aktuari.drawdown.compute` on the stored rankings (164 monthly `listings/historical` snapshots,
2013-05..2026-12, read from the stored bodies on the host) and the live `lifetable.json`; the same as the
`/jadual-hayat/#drawdown` section prints. 0 API calls. 602,622 asset-months qualify (a price in at least one earlier
ranked month); 7,626 assets ranked in the latest snapshot have a drawdown band. Rate = left the ranking within 12
months; 95% Wilson interval on different assets.

| Rank | Less than 50% below the earlier high | 50–89% | 90% or more |
| --- | --- | --- | --- |
| #1–#100 | 2.2% (1.4–3.5) | 1.7% (0.9–3.1) | 0.8% (0.2–2.8) |
| #101–#500 | 7.7% (6.8–8.7) | 7.9% (6.9–9.0) | 10% (8.6–12) |
| #501–#1,000 | 13% (12–14) | 8.4% (7.5–9.4) | 8.1% (7.1–9.2) |
| #1,001–#2,500 | 16% (15–18) | 16% (15–17) | 19% (18–20) |
| #2,501–#5,000 | 19% (18–19) | 19% (18–20) | 26% (25–27) |
| #5,001 or lower | 50% (49–51) | 49% (48–49) | 48% (47–49) |
| Every rank | 24.8% (24.2–25.4) | 25.8% (25.3–26.4) | 30.5% (29.9–31.2) |

Over every rank the deepest drawdown leaves more often; inside one rank band its interval lies above the shallowest
band's in 2 of 6 bands, below it in 2 and overlaps in 2. `tests/test_drawdown.py`: 15 tests (hand-counted fixtures,
reuse of the stored part, the page and card in EN and MS); with the peak taken over the whole series instead of up
to month t, the suite fails. `make check`: 502 tests, OK. Browser check of a preview built from the live life table:
no horizontal overflow and no console error on Chromium 1440, WebKit iPhone 13 and WebKit 320 px, EN and MS.

## Cohorts page: share active out of every listed status (release 1.1.41, 2026-12-08, ADR 0044)

Model recomputed from the stored catalogue snapshot 2026-12-07T19:00:55Z (no new call); site built with a small
catalogue and shot with Chromium 1440 x 900 (light and dark), WebKit iPhone 13 and WebKit 320 px, `/kohort/` and
`/ms/kohort/`: first `<h2>` is `c-active-share`, then `c-census`, then `c-quarter`; page width = viewport width in
every run; design detector 0 findings. Group counts add up to the 39,422 listed assets in each dimension.

| Group | Listed | Active | Share active (95% interval) |
|---|---|---|---|
| All listed assets | 39,422 | 7,754 | 19.7% (19.3–20.1%) |
| Chain: Solana | 3,962 | 1,442 | 36.4% (34.9–37.9%) |
| Chain: Ethereum | 12,618 | 2,214 | 17.5% (16.9–18.2%) |
| Chain: BNB | 10,730 | 1,631 | 15.2% (14.5–15.9%) |
| Tag: bnb-chain-ecosystem | 4,749 | 2,721 | 57.3% (55.9–58.7%) |
| Tag: memes | 3,546 | 256 | 7.2% (6.4–8.1%) |
| Tag: none of the listed tags | 22,586 | 816 | 3.6% (3.4–3.9%) |

## Hero first screen (release 1.1.37, 2026-12-08, ADR 0043)

Command: `python e2e/hero.py <site> <shots>` (Chromium 1440 x 900, WebKit iPhone 13 390 x 664, WebKit 320 x 640;
English `/` and Malay `/ms/`). Before = the live site at release 1.1.36; after = release 1.1.37 built from the live
model with a small catalogue. "Card" = bottom of `#coins-like-this` in CSS px; the first screen is the viewport
height.

| Run | Language | Headline lines before → after | Card bottom before → after | Viewport |
|---|---|---|---|---|
| Chromium 1440 x 900 | EN | 8 → 3 | 1,420 → 832 | 900 |
| Chromium 1440 x 900 | MS | 8 → 3 | 1,493 → 880 | 900 |
| WebKit iPhone 13 | EN | 6 → 4 | 1,253 → 584 | 664 |
| WebKit iPhone 13 | MS | 7 → 5 | 1,383 → 634 | 664 |
| WebKit 320 px (overflow only) | EN | 6 → 4 | 1,275 → 600 | 640 |
| WebKit 320 px (overflow only) | MS | 7 → 5 | 1,420 → 665 | 640 |

The search and the examples row end inside the first screen in every run (after: 417–479 px desktop, 385–475 px
iPhone 13). No page overflows (`scrollWidth = clientWidth`) in any run. At 320 px the Malay card ends 25 px below the
fold; that width is held to "no overflow" only. `e2e/likethis.py` on `/` and the Pepe asset page: 12 checks, 0 failed.

## Survivorship: the life table counted over today's survivors (release 1.1.36, 2026-12-08, ADR 0042)

Command: `aktuari.survivorship.compute` on the live `lifetable.json` (164 monthly rankings, 2013-05..2026-12) and
`catalogue.json` (listing status of 2026-12-07); the same as the `/jadual-hayat/#survivorship` section prints. 0 API
calls. Share still ranked 24 months after entering, per 1,000, 95% Greenwood log-log interval:

| Counted over | Assets on the curve | Left the ranking | Still ranked at 24 months |
|---|---|---|---|
| Only assets active today (`survivorship.statuses` = active) | 7,736 | 5 | 999 (998–1,000) |
| Every asset, including those that left | 34,314 | 25,779 | 398 (393–404) = the life table's `all` |
| (for reference) inactive today | 1,587 | 1,584 | 199 (180–219) |
| (for reference) untracked today | 24,680 | 23,880 | 271 (266–277) |

A table built from today's active list would say almost every coin is still ranked two years on; counting the
assets that left gives 398. `tests/test_survivorship.py`: 10 tests; with the every-asset count filtered to active
assets (sabotage) 3 of them fail. `make check`: 481 tests.

## Coins like this one card (release 1.1.33, 2026-12-08, ADR 0041)

Command: `python3 -m aktuari bina` from the stored data (model, life table) with a catalogue cut to 105 assets, then
`e2e/likethis.py <site> <shots> /aset/24478/ /aset/35336/ "/aset/?id=9" "/aset/?id=16" /` in Chromium 1440×900,
WebKit iPhone 13 and WebKit 320 px, English and Malay: 30 checks, 0 failed. Card shown with "not a forecast" /
"bukan ramalan" in every run, no horizontal overflow of the page or the card, no console errors. On asset pages the
card starts inside the first screen (Pepe on iPhone 13: top 386 px of a 664 px viewport).

| Page | Card |
|---|---|
| `/aset/24478/` Pepe, #1–#100, 24–47 months | 1.0% (322 different assets, 95% interval 0.3–2.8%); #5,001 or lower, same age 39%; any rank ranked 43 months or more 27% |
| `/aset/35336/` OFFICIAL TRUMP, #101–#500, 12–23 months | 9.6% (1,982 different assets, 8.4–11%); #1–#100, same age 1.3%; any rank 29% |
| `/aset/4195/` FTX Token, #101–#500, 48 months or more | 1.2% (491 different assets, 0.5–2.6%); #1–#100, same age 0.7%; any rank 15% |
| `/aset/1/` Bitcoin | no rate: ranked in the first monthly ranking, so its age is not known |
| `/aset/?id=9` (client page, untracked) | no rate: not in the latest ranking, last ranked #1,392 in 2020-02; year-added line |
| `/` home hero | the Pepe card, titled "Coins like Pepe" |

`make check`: 471 tests, OK, and the sample site builds in the same run (release 1.1.33).

## Rank-band table labels on phones (release 1.1.27, 2026-12-08)

Command: a Playwright WebKit check of `/jadual-hayat/#rank-bands`, built from the stored data, at iPhone 13 and 320 px
wide, in English and Malay. Each end of a rank range (`#1,001`) is one box of text on one line in all 4 runs (before
the fix WebKit broke `#1,001–#2,500` after `#` and `,`); horizontal overflow 0 in all 4. `make check` on the host:
462 tests, OK, and the sample site builds in the same run.

## Rank-band hazard: leaving the ranking within a year by rank and age (release 1.1.25, 2026-12-08, ADR 0038)

Command: `python3 -m aktuari.rank_hazard data/lifetable.json` on the host (the life table read from the stored monthly
rankings 2013-05..2026-12; 0 API calls). `make check` on the host: 455 tests, OK, and the sample site builds in the
same run.

One observation = one asset in one monthly snapshot where it is ranked; it left when it is missing from the last 3 of
the 12 snapshots after it. 635,723 observations of 32,048 assets (snapshots 2013-06 to 2025-12), 181,223 followed by
leaving within 12 months. Each cell: share of observations that left, 95% Wilson interval with n = different assets
(conservative), and that number of different assets.

| Rank at the snapshot | ranked 0–11 months | ranked 12–23 months | ranked 24–47 months | ranked 48+ months |
| --- | --- | --- | --- | --- |
| #1–#100 | 4.8% (3.6–6.4) · 917 | 1.3% (0.6–2.8) · 454 | 1.0% (0.3–2.8) · 322 | 0.7% (0.1–4.0) · 130 |
| #101–#500 | 14.3% (13.2–15.5) · 3,520 | 9.6% (8.4–11.0) · 1,982 | 4.9% (3.9–6.2) · 1,328 | 1.2% (0.5–2.6) · 491 |
| #501–#1000 | 12.3% (11.3–13.3) · 3,880 | 8.8% (7.7–10.0) · 2,391 | 8.5% (7.3–9.8) · 1,901 | 6.1% (4.6–8.1) · 768 |
| #1001–#2500 | 15.8% (14.9–16.7) · 6,583 | 20.6% (19.4–21.9) · 4,057 | 18.5% (17.3–19.9) · 3,442 | 16.5% (14.8–18.3) · 1,775 |
| #2501–#5000 | 23.1% (22.5–23.7) · 18,237 | 19.9% (18.8–21.0) · 5,472 | 23.8% (22.4–25.3) · 3,265 | 26.2% (24.0–28.6) · 1,377 |
| #5001 and lower | 57.4% (56.7–58.1) · 20,538 | 46.1% (45.1–47.1) · 9,022 | 39.5% (38.1–40.9) · 4,586 | 30.7% (28.4–33.0) · 1,536 |

FTX Token (id 4195) in July 2022: rank #21, ranked for 35 months, so the cell #1–#100, 24–47 months: 1.0% (0.3–2.8).

Walk-forward: each year's cell rates forecast only from observations whose 12-month window ended before that year,
compared with the observations made in that year (cells with at least 30 different assets on both sides).

| Year | Seen up to | Cells scored | Below the band | Inside | Above |
| --- | --- | --- | --- | --- | --- |
| 2015 | 2014-12 | 1 | 0 | 1 | 0 |
| 2016 | 2015-12 | 3 | 1 | 1 | 1 |
| 2017 | 2016-12 | 7 | 5 | 2 | 0 |
| 2018 | 2017-12 | 9 | 9 | 0 | 0 |
| 2019 | 2018-12 | 12 | 12 | 0 | 0 |
| 2020 | 2019-12 | 15 | 13 | 2 | 0 |
| 2021 | 2020-12 | 15 | 14 | 1 | 0 |
| 2022 | 2021-12 | 17 | 16 | 1 | 0 |
| 2023 | 2022-12 | 22 | 16 | 6 | 0 |
| 2024 | 2023-12 | 23 | 16 | 3 | 4 |
| 2025 | 2024-12 | 24 | 15 | 3 | 6 |
| All | | 148 | 117 | 20 | 11 |

20 of 148 rates fell inside the forecast's 95% band. The rates from earlier years did not hold; mostly fewer assets
left than the earlier years suggested.

| Check | Result |
| --- | --- |
| `tests/test_rank_hazard.py` (11 tests; FTX Token shape 4195 counted by hand, a gap closed by month 12, unknown outcomes left out, interval by different assets) | OK |
| Leak check: the forecast read with every snapshot (no cut) | `test_the_forecast_for_a_year_reads_nothing_from_that_year_or_later` fails |
| Exit rule changed to "missing from all 12 next snapshots" | 4 tests fail |

## Tag coverage and findings without the no-tag group (release 1.1.24, 2026-12-08, ADR 0037)

Command: `make check` on the host: 436 tests, OK, and the sample site builds in the same run. Live numbers from
`aktuari kira` on a copy of the stored responses (snapshot 2026-12-07T19:00:55Z), then `tools/recompute.py`.

| Check | Result |
| --- | --- |
| Assets carrying one of the 12 listed tags, by status | active 6,938 of 7,754 (89.5%) · inactive 32 of 1,751 (1.8%) · untracked 9,866 of 29,917 (33.0%) |
| Same, added in 2021 / 2022 | active 89.7% (910) against untracked 30.6% (7,026) / active 83.0% (500) against untracked 9.4% (5,265) |
| `test_tag_coverage_by_status` (`tests/test_year_findings.py`), hand-counted fixture | OK |
| `test_the_no_tag_group_is_never_one_side_of_a_finding`, `test_an_excluded_group_is_never_one_side_of_a_finding` | OK; with `findings.excluded` returning an empty set both fail |
| Findings after the rule | year findings 3 (`2022-chain-ethereum-vs-native`, `2025-tag-bnb-chain-ecosystem-vs-memes`, `2024-tag-solana-ecosystem-vs-memes`); inactive-share findings 1 (`chain-native-vs-solana`); before: 5 and 2 |
| `tools/recompute.py` on that model | 6,358 of 6,358 bodies match their receipts; 1,861 numbers, 5 findings, 0 differences (tag coverage and the exclusion checked by the separate recount) |
| Browser checks on a local build of that model (Chromium 1440, WebKit iPhone 13, Chromium 320 px; light and dark; `/dapatan/`, `/ms/dapatan/`, `/`) | 18 of 18 with no horizontal overflow |

## Months since the first ranking (release 1.1.23, 2026-12-08, 00:30–01:00 UTC)

Command: `make check` on the host: 431 tests, OK, and the sample site builds in the same run.

| Check | Result |
| --- | --- |
| `test_months_since_first_ranking_counts_calendar_months` (`tests/test_site_lifetable.py`): first ranked 2019-08, ranked in 2026-12 | 88 months; the release 1.1.22 code prints 89 (test fails on it) |
| Same test, first ranked 2025-11 | 13 months |
| Cohort line and chance of leaving on the same page | read at the same age as the line (88 and 13), static and client pages |
| Life table, exit chances by age, fixtures | unchanged (`tests/test_rank_history.py`, `tools/make_life_fixture.py --check` OK) |

## Demo video v4 linked everywhere (release 1.1.20, 2026-12-07, 23:00–23:30 UTC)

The v4 cut (80.0 s, sha256 `e545f0cf55b6…`, measured below) was on YouTube (unlisted) until the v5 cut replaced it on every link (release 1.1.53).
The README, the home page check (config `demo_video`, now 80 s), the deck's last slide and the DoraHacks submission link
it; the 2026-12-05 cut stays online because the X post links it.

| Check | Result |
| --- | --- |
| YouTube Data API `videos.list` | `uploadStatus` processed, `privacyStatus` unlisted, not made for kids, 1 min 21 s as shown by YouTube |
| oEmbed for the v4 link | HTTP 200 |
| Numbers spoken and shown in v4 against the live site (398, 393–404, 760, 256, #7, #21, #369, 26,268, 24,680, 1,588) | all present on `/`, `/jadual-hayat/` and `/aset/4195/` at 23:00 UTC |
| Final file re-measured: loudness, peak, black frames | −16.5 LUFS integrated, true peak −3.1 dBTP, 0 black stretches ≥ 0.1 s (`ffmpeg ebur128`, `blackdetect`) |
| `make check` on the host | 422 tests, OK |

## Census counts linked to the map calls (release 1.1.15, 2026-12-07, 21:00–21:10 UTC)

Command: `make check` on the host: 420 tests, OK (two new tests fail on release 1.1.14: the census counts linked to
`#data`, and the data section listed no endpoint). Deployed `f990531-202612072101`; the live site was then rebuilt from
the stored snapshot with no network (life table unchanged: 34,314 assets on the curve, 25,779 no longer ranked, median
18 months).

| Check on the live site | Result |
| --- | --- |
| Home page numbers linking to `/resit/#e-v1-cryptocurrency-map` (EN / MS) | 7 / 7 |
| `/kohort/` census numbers linking there | 4 |
| `/resit/#data` endpoint lines, each a link to its calls | 4 |
| Number links on every page whose anchor is missing on its receipts page | 0 of 37,858 |
| `tools/receipt_links.py` on the live build | 176 numbers, 0 unlinked |
| A census number opens the map calls; no sideways scroll on `/resit/` (Chromium 1440, WebKit iPhone 13, WebKit 320; EN and MS) | 6 of 6 |

## Recount of the 7 December snapshot and the gap rounding fix (release 1.1.12, 2026-12-07, 20:10–20:20 UTC)

Snapshot 2026-12-07T19:00:55Z from the nightly refresh (407 calls, 396 credits, 19:00:02 to 19:16:34 UTC).

| Check | Result |
| --- | --- |
| `tools/recompute.py` on the live model | 6,358 of 6,358 stored bodies match their receipts; 1,859 numbers, 8 findings; **1 difference**: `year_findings.2022-chain-ethereum-vs-native.diff_points`, model 10.08, recount 10.09 |
| Cause | The model took the gap from the two shares after rounding each to 6 decimals: 0.140454 − 0.039604 = 10.085 points, stored as 10.08. From the counts, 167 of 1,189 against 20 of 505 is 10.08502, so 10.09. On 6 December the same pair was 168 of 1,189 and the two roads agreed. The site prints gaps to one decimal (10.1 either way), so no page changed |
| Fix | `aktuari.findings.gap_points` takes the gap from the counts, for the inactive-share findings and the same-year findings. Two regression tests (`tests/test_groups.py`, `tests/test_year_findings.py`) fail on the old code (10.08) and pass on the new |
| `aktuari kira` with the fix on a copy of the same stored responses, then `tools/recompute.py` | 6,358 of 6,358 bodies match; 1,859 numbers, 8 findings, 0 differences; only `year_findings` differs from the live model |
| `tools/recompute_lifetable.py` on the live store | 243 bodies match their receipts; 175 numbers, 0 differences |
| `make check` on the remote runner | 417 tests, OK; the sample site builds (9,370 pages) |

The live model kept 10.08 until the server ran release 1.1.12 (the host had 18 GB free at 20:18 UTC, under the
20 GB the deploy script requires). Release 1.1.12 went live later the same evening; see the next section.

## Release 1.1.12 on the live site (2026-12-07, 20:40–20:45 UTC)

The deploy script ran once the host had 22 GB free. It built image `1f0e237-202612072040`, checked the six H4 routes and
the `/ms/` routes (all HTTP 200, HTML `Cache-Control: no-cache, no-transform`), then the live site was recomputed and
rebuilt from the stored 7 December snapshot with that image (no API call, no credits).

| Check | Result |
| --- | --- |
| `aktuari kira` + `aktuari bina` with the deployed image, snapshot 2026-12-07T19:00:55Z | Life table: 34,314 assets on the curve, 25,779 no longer ranked, median 18 months; 19,194 pages |
| `tools/recompute.py` on the live model | 6,358 of 6,358 stored bodies match their receipts; 1,859 numbers, 8 findings, **0 differences** (`year_findings.2022-chain-ethereum-vs-native.diff_points` is now 10.09) |
| `tools/recompute_lifetable.py` on the live store | 243 bodies match their receipts; 175 numbers, 0 differences |
| Live home page | HTTP 200 three times, 10 s apart; the 2022 Ethereum finding reads 167 of 1,189 (14.0%) against 20 of 505 (4.0%), a gap of 10.1 points, as before |
| Link preview check on `https://aktuari.sasateguh.com/` | Passed (preview image 110 KB) |

## Demo video (v4, 2026-12-07, live site captured 19:35–19:37 UTC, snapshot 2026-12-07T19:00 UTC)

Built like v3 (browser captures of the live site, Hyperframes, narration, burned-in English captions), with a shorter
storyboard: the life table first, then two entry years, BitConnect searched on a phone (WebKit, iPhone 13) with its
rank chart, FTX Token (active, rank fallen), the two status labels, and a number followed to its receipt and the live
call. Desktop captures: Chromium 1920 × 1080 at device scale 2, reduced motion; 0 console errors. Every number shown
or spoken:

| On screen | Value | Source |
|---|---|---|
| Life table | of every 1,000 assets that entered the monthly ranking, 398 still ranked 2 years later (95% CI 393–404) | `/jadual-hayat/` heading and table |
| Two entry years | 2018: 760 per 1,000 at 2 years; 2023: 256 | `/jadual-hayat/` table, 2-year column; home page |
| BitConnect (id 1513), phone | search "bitconnect": 4 assets; highest rank #7 in 2017-11; last ranked #671 in 2018-08; untracked today | `/aset/?id=1513`, as captured |
| FTX Token (id 4195) | active; highest rank #21 in 2022-07; #369 in the 2026-12 ranking | `/aset/4195/`, as captured |
| Status labels | inactive is a label used before 2019 (1,620 of the 1,751 inactive assets added earlier); untracked from the middle of 2019; 26,268 assets once ranked and not active today: 24,680 untracked, 1,588 inactive | home page, as captured |
| Receipts | `/resit/#rankings`: 243 ranking calls, 7,445 credits; per-call rows with endpoint, parameters, HTTP status, credits and SHA-256 | `/resit/`, as captured |
| Live call for id 4195 | HTTP 200, 1 credit, `/v2/cryptocurrency/info`, source `live`, fetched 2026-12-07T19:36:44Z | the asset page's proof button, as captured |

Measured on the final file (1920 × 1080, H.264 + AAC):

| Measure | Value |
|---|---|
| Length | 80.0 s video, 80.0 s audio; storyboard target 75–85 s |
| Loudness | −16.5 LUFS integrated, true peak −3.1 dBTP; before the loudness pass −14.4 LUFS |
| Frame 0 | the life table page heading "Of every 1,000 assets that entered CoinMarketCap's monthly ranking, 398 were still ranked 2 years later" |
| Captions | 28 burned-in caption groups (the end card is on screen as text) and a matching `.srt` of 31 entries |
| Transcript of the final audio (speech-to-text) | matches the script word for word except "Aktuari", heard as "Actuary" |
| Render | 3 min 12 s in a remote sandbox; loudness pass on the build host |

## Walk-forward: did the earlier years predict the next one? (P8, ADR 0035; 2026-12-07)

Read from the life-table document built from the 243 stored monthly ranking pages (2013-05..2026-12); no API call.
For each entry year, the share still ranked 24 months after entering, forecast only from the assets that entered
before that year, each watched up to the last snapshot before it, then compared with what happened. The "Happened"
column equals the life table's own 2-year value for that year. Computed in 0.7 s on the host.

| Entered | Assets | Watched up to | Earlier assets | Forecast per 1,000 (95%) | Happened per 1,000 | Result |
| --- | --- | --- | --- | --- | --- | --- |
| 2016 | 342 | 2015-12 | 1,088 | 561 (528–593) | 474 | below |
| 2017 | 761 | 2016-12 | 1,430 | 452 (421–483) | 539 | above |
| 2018 | 1,244 | 2017-12 | 2,191 | 526 (499–552) | 760 | above |
| 2019 | 694 | 2018-12 | 3,435 | 544 (521–567) | 735 | above |
| 2020 | 1,878 | 2019-12 | 4,129 | 607 (589–624) | 559 | below |
| 2021 | 6,136 | 2020-12 | 6,007 | 635 (620–650) | 387 | below |
| 2022 | 6,068 | 2021-12 | 12,143 | 667 (654–679) | 321 | below |
| 2023 | 4,895 | 2022-12 | 18,211 | 513 (503–522) | 256 | below |
| 2024 | 5,173 | 2023-12 | 23,106 | 424 (417–431) | 358 | below |

Outside the forecast's 95% band in 9 of 9 scored years: lower than forecast 6 times, higher 3 times; every forecast
from 2020 on was too high. Brier score per asset over 27,191 assets (lower is better): walk-forward 0.2778, today's
overall rate (uses the future) 0.2372, each year's own rate (the floor for one rate per year) 0.2206; one in two for
every asset scores 0.25. 2014 and 2015 are not scored (nothing earlier reached 24 months on their cut; 2013 has 56
assets), 2025 and 2026 are not (outcomes at 24 months not known yet).

Unit tests (`tests/test_lifetable_backtest.py`, 7): the leak test fails when the fit watches to the end of the data
instead of the cut (5 of 7 tests fail on that change), and the "exit seen only later" test fails when months after
the cut are read. `make check` on the remote runner after 1.1.10: 415 tests OK, the sample site builds (9,370 pages).

## Rank history on asset pages (P2, ADR 0034; 2026-12-07)

Read from the 243 stored monthly ranking pages; no API call. `aktuari kira` on the host read `cmc_rank` for 34,321
assets in 62 s (first run; later runs reuse the part while the bodies are the same). The life-table document grew
from about 0.7 MB to 4.8 MB.

Four named assets on the live site after deploying `83f0d67-202612071735` and rebuilding from the stored snapshot
(19,198 pages):

| Asset (id) | Page | Highest rank | Latest or last rank | Chance of leaving within 12 months, assets ranked as long |
| --- | --- | --- | --- | --- |
| Bitcoin (1) | static | #1, 2013-05 | #1, 2026-12 | not given: in the first snapshot |
| FTX Token (4195) | static | #21, 2022-07 | #369, 2026-12 | 89 months: 15% (95% interval 13–18%) |
| Terra (20314) | static | #88, 2023-02 | #638, 2026-12 | 55 months: 23% (22–25%) |
| BitConnect (1513) | client (`/aset/?id=1513`) | #7, 2017-11 | last ranked #671, 2018-08 | not given: no longer ranked |

`e2e/ranks.py https://aktuari.sasateguh.com /aset/1/ /aset/4195/ /aset/20314/ "/aset/?id=1513"`: 24 checks
(Chromium 1440, WebKit iPhone 13, WebKit 320 px; English and Malay), 0 failed: the visible chart has a drawn line,
the sentences are filled in, no horizontal overflow, no clipped text, no console errors. The same script on the
first build found the `#10,000` gridline label clipped on the left in all 18 checks; the left margin was widened.

Size of the live site folder: 405 MB before, 537 MB after (+33%). A static asset page carried two inline charts
(wide and narrow): `/aset/4195/` 15,293 bytes before, 22,561 after. The life index (`indeks/hayat`) 2 MB before,
4 MB after, with the ranks only for assets without a static page.

That growth was over the 20% limit set for this change, and release 1.1.9 cut it: one chart per page whose viewBox
scales (the text size steps with the screen width in CSS), coordinates in whole units, the line in relative steps.
Rebuilt from the same snapshot with `f5a82b0-202612071809`: the site folder is 467 MB on disk (`du -sm`, +15% on
405 MB) and 378.4 MB of file content (`du -s --apparent-size`, +18.4% on 319.6 MB before the rank chart, 434.5 MB
with two charts). `/aset/4195/` is 18,537 bytes (+21% on the page before the chart; two charts were +48%),
`/aset/1/` 16,299. `e2e/ranks.py` on the live site, same four pages, both languages, three browsers: 24 checks,
0 failed; the screenshots were read (the `#10,000` label, the `#1` peak of Bitcoin in the top margin, 320 px).
`make check` on the remote runner after 1.1.9: 408 tests OK (two new: relative steps, the #1 label).

`make check` on the remote runner: 406 tests OK, the sample site builds (9,370 pages). `meta-awam` LULUS.

## Search on the first screen (P5, ADR 0033; 2026-12-07)

Bottom of the home page search field, in CSS pixels from the top of the viewport (`getBoundingClientRect().bottom`),
English / Malay. Before: the live site at release 1.1.5. After: a build of this release from the live snapshot
(model, life table and nine catalogue rows), served locally. The browser check in `e2e/flows.py` now fails when the
field or its button ends below the viewport.

| Browser and viewport | Viewport height | Before (EN / MS) | After (EN / MS) | Device frames start (after, EN / MS) |
| --- | ---: | ---: | ---: | ---: |
| Chromium 1440×900 | 900 | 971 / 971 | 783 / 811 | 386 / 388 |
| WebKit iPhone 13 (390×664) | 664 | 1,020 / 1,133 | 514 / 554 | 532 / 572 |
| WebKit 320×640 | 640 | 977 / 1,037 | 468 / 523 | 486 / 541 |

No horizontal overflow on the home, method and asset pages at any of these sizes, and no console errors.
`make check` on the remote runner: 394 tests OK, the sample site builds (9,370 pages).

Live, after deploying `bc11728-202612071634` and rebuilding the site from the stored snapshot (19,198 pages):
`e2e/shots.py https://aktuari.sasateguh.com --symbol PEPE --untracked bitconnect` ran 134 checks; the home journey
with the new first-screen check passed on all six runs (Chromium 1440, WebKit iPhone 13, WebKit 320 px; English and
Malay), no horizontal overflow, no console errors. 6 checks failed, all the search journey: the first PEPE result
(id 10268) has only a client page, which the journey did not accept. With release 1.1.7 the same journey passes on
Chromium 1440 and WebKit iPhone 13 in both languages (4 of 4). `meta-awam` LULUS; `rupa banding`: 0 taste findings
for the live site.

## Proof button after close (P4, ADR 0032; 2026-12-07, 15:12 UTC)

`python3 tools/measure_floor.py --data data` on the host, in the deployed image with this release's code mounted and the
API key from the environment (the key is in neither output). `/v1/key/info` went through the receipted client. A first
`/v1/key/info` seven minutes earlier (15:05 UTC, 0 credits, same 9,856) was sent outside it and has no receipt.

| Measure | Value |
|---|---|
| `/v1/key/info` | HTTP 200, `credit_count` 0, receipt SHA-256 `cdf7b562ab9b…`, fetched 2026-12-07T15:12:03Z |
| Month used · monthly limit · reset | 9,856 · 450,000 (event plan) · 2027-01-01T00:00:00Z |
| Live calls in December so far | 40 calls, 33 credits (live-call store) |
| One event refresh (6 Dec) | 396 calls, 396 credits: `info` 395, `listings/latest` 1, `map` 9 pages at 0, `key/info` 2 at 0 |
| `ambil --mode basic --dry-run` | 12 calls, 10 credits simulated; info ids wanted 0 (the snapshot compared with itself) |
| Ids a Basic refresh wants, from the stored `map` bodies | 7,765–7,900 a day over 13 day pairs (24 Nov – 6 Dec); new ids 0–31 a day |
| Ids a Basic refresh can ask for at a budget of 25 | 1,500 (highest ids first, so every new id) |

A Basic refresh therefore spends its whole budget every day. Projection and floor, from
`aktuari.proof.basic_refresh_need` with the config of this release:

| Item | Credits |
|---|---|
| Used at close: 9,856 + 3 event refreshes at 397 + about 150 live calls, rounded up (`proof.month_used_at_basic`) | 11,200 |
| Left on the Basic month of 15,000 | 3,800 |
| Basic refreshes to the reset: 23 days (rounded up) × `refresh.basic_daily_credit_budget` 25 | 575 |
| Live calls between two `/v1/key/info` checks: 6 a minute × 60 minutes | 360 |
| Need | 935 |
| `proof.shutdown_below_monthly_credits` (was 7,000) | 1,000 |
| Credits for live calls on the first Basic day | 2,800 |

With the previous values (budget 300, floor 7,000) the need was 7,260 and the floor was above the 3,800 left, so the
live call would have answered only from the cache for the whole judging period. `tests/test_proof_floor.py` fails on
those values and passes on these.

## Ranking calls on the receipts page (2026-12-07, release 1.1.3)

Measured on the live site after deploying `27c1d63` and rebuilding the site from the stored data with no network (0 API
calls). The life table document was recomputed from the rankings store; its numbers did not change (34,314 assets on
the curve, 25,779 no longer ranked, median 18 months).

| Check | Before | After |
|---|---|---|
| `/resit/` has `id="rankings"` | no | yes |
| Ranking calls listed (`<tr id="k-…">`) | 0 | 243 (= stored `listings/historical` receipts the life table read) |
| Heading | none | "Life table: 243 calls, 7,445 credits" (sum of the stored receipts' credits) |
| `grep -c 'limit=5000'` on `/resit/` | 1 | 2 |
| `data/rankings-receipts.csv` lines | missing | 244 (header + 243) |
| `/resit/` size | 75,143 bytes | 145,851 bytes (1.94×) |
| Life-table number links (`/jadual-hayat/`) | `/resit/#data` | 22 × `/resit/#rankings` |
| `tools/receipt_links.py` on the built site | — | 176 numbers, 0 unlinked; 0 missing anchors (EN, MS) |
| Sideways scroll with the calls open, Chromium 1440 / WebKit iPhone 13 / WebKit 320 px × EN, MS | — | 0 of 6 |

New tests fail on the previous code and pass now: `tests.test_site_lifetable.RankingReceipts` (3) and
`tests.test_lifetable.FromStore.test_source_keeps_the_receipt_of_every_page_read`. `make check`: 382 tests OK.

## Live call reply block width (P10, 2026-12-07)

The JSON reply under "Show the live CoinMarketCap call" ran wider than the reading column at 1440 px (1,024 px wide
next to 672 px paragraphs) and scrolled sideways inside itself on the client page (`scrollWidth` 1,056 > `clientWidth`
1,022). `e2e/flows.py` `proof_flow` now fails when the block's `scrollWidth > clientWidth` or its right edge passes the
paragraph above it; `e2e/shots.py` runs it on the static asset page and on `/aset/?id=` (a built folder gets a fixed
answer of the server's shape). Measured with `proof_flow` alone on Chromium 1440×900, WebKit iPhone 13 and WebKit 320 px,
on the static page, the client page and the Malay static page:

| Where | CSS | Proof checks failed |
|---|---|---|
| Live site, before deploy | old | 9 of 9 (reply overflow on every page and width) |
| Fixture build | old `assets.css` | 9 of 9 |
| Fixture build | new `assets.css` | 0 of 9; page overflow 0 of 9 |
| Live site after deploy `ca24ee2-202612071309` | new | 0 of 9; every answer HTTP 200 from the server; page overflow 0 of 9 |

The live pages are the real build in the data folder, which `deploy/deploy.sh` does not rebuild: after the image was
deployed the site was rebuilt with that image (`python -m aktuari bina --out data/site.next`, no network, 0 API calls,
19,198 pages), swapped in and the container restarted, the same swap `deploy/refresh.sh` makes.

## Summary of the PRD measures H1–H7 (2026-11-23; H6 and H7 measured again 2026-11-27)

Each row points to the section below that holds the measurement. "Not met" rows are reported as measured.

| Id | Measure | Target | Measured | Result |
|---|---|---|---|---|
| H1 | Active + inactive assets with a usable birth date (`date_added`) | ≥ 95 %, n per status | 9,640 of 9,640 (100 %); active 7,890, inactive 1,750, untracked 29,710 counted apart (F1b, snapshot 2026-11-23T13:48:23Z) | met |
| H2 | Kaplan–Meier, Greenwood log-log band and log-rank against lifelines | difference ≤ 1e-6 | largest 2.1e-14 (H2) | met |
| H3 | `make check` offline from the fixture | green, < 60 s | green; 296 tests, 11 s on the remote runner at release (H3 and H4); 109 s in a clean copy on the shared build host (J3) | met on the runner, not on the busy host |
| H4 | Live site: main pages 200, TTFB p95 from the host, no horizontal overflow on WebKit iPhone 13 | all pass, p95 < 500 ms | at release: 9 of 9 pages 200; p95 827 ms then 413 ms in two runs of 20; 0 failed of 113 browser checks (H3 and H4) | pages and overflow met; p95 met on one of two runs |
| H5 | Credits per day after 2026-12-09T23:59Z (Basic mode), mean of 3 daily refreshes | ≤ 300 | simulated only: 10 credits for 12 planned calls on the 2026-12-05 snapshot; December ceiling 10,175 of 15,000 (Basic plan after close, below); the measured mean is due after 2026-12-12 | simulated, not yet measured |
| H6 | Numbers on finding pages that link to their receipts | 100 % | 136 of 136 measured numbers on 4 pages; the only plain number is the "95%" of "95% CI" (F1) | met |
| H7 | Findings with n, 95 % CI and exact query; recount from raw responses | ≥ 3 findings, 0 differences | 2 share findings and 1 fate finding; 437 numbers recounted, 0 differences (F1) | recount met; 2 share findings, below the 3 asked for |

## Life table (PK4, ADR 0031; 2026-12-06, monthly rankings 2013-05..2026-12, 0 API calls)

Built by `aktuari kira` from the 243 stored `listings/historical` pages of ADR 0028 (one per date and `start`, newest answer per page). Recount `tools/recompute_lifetable.py`: 243 bodies match their receipts, 175 numbers compared, 0 differences (on the host copy, before deploy).

- Assets ever ranked: 34,321; in the first snapshot (2013-05, left out of the curves): 7; on the curves: 34,314; left the ranking (missing from the last 3 snapshots): 25,779; still ranked: 8,535; ranked in the latest snapshot: 7,783; with a gap of 6 months or more: 1,177; ranked but not in today's map: 311.
- Median time ranked, all entries: 18 months (95% CI 17–18).

Still ranked per 1,000 (95% Greenwood log-log interval), by year of entry; `-` = fewer than 10 assets could be watched that long; years under 100 assets get no curve.

| Entered | Assets | 1 year | 2 years | 3 years | 5 years | 8 years | Median months |
|---|---:|---:|---:|---:|---:|---:|---:|
| All entries | 34,314 | 597 (591–602) | 398 (393–404) | 290 (285–295) | 158 (153–163) | 86 (81–91) | 18 (17–18) |
| 2013 | 56 | no curve | | | | | |
| 2014 | 663 | 600 (562–636) | 430 (392–467) | 356 (320–392) | 210 (180–241) | 148 (122–176) | 18 (17–22) |
| 2015 | 369 | 593 (542–642) | 409 (359–459) | 312 (265–359) | 187 (149–228) | 144 (110–181) | 16 (14–20) |
| 2016 | 342 | 719 (668–764) | 474 (420–525) | 307 (259–356) | 228 (185–274) | 187 (148–230) | 23 (21–25) |
| 2017 | 761 | 750 (718–780) | 539 (503–573) | 428 (393–463) | 318 (285–351) | 200 (172–229) | 28 (25–33) |
| 2018 | 1,244 | 891 (872–907) | 760 (735–782) | 607 (579–633) | 368 (341–395) | 152 (133–172) | 46 (44–48) |
| 2019 | 694 | 893 (868–914) | 735 (700–766) | 604 (566–639) | 372 (336–408) | - | 44 (42–49) |
| 2020 | 1,878 | 800 (782–818) | 559 (536–581) | 399 (377–421) | 224 (205–243) | - | 28 (27–30) |
| 2021 | 6,136 | 589 (577–602) | 387 (375–399) | 296 (285–307) | 154 (145–163) | - | 17 (16–18) |
| 2022 | 6,068 | 509 (496–521) | 321 (309–332) | 216 (205–226) | 100 (93–108) | - | 13 (12–14) |
| 2023 | 4,895 | 419 (405–432) | 256 (244–268) | 161 (150–171) | - | - | 9 (8–10) |
| 2024 | 5,173 | 597 (583–610) | 358 (345–371) | 284 (271–298) | - | - | 17 (16–18) |
| 2025 | 3,769 | 600 (584–616) | 454 (436–472) | - | - | - | 18 (17–19) |
| 2026 | 2,266 | 879 (860–896) | - | - | - | - | - |

Chains within one entry year (both groups ≥ 500 assets, old enough for 24 months; finding = log-rank p < 0.05, intervals apart at 24 months, gap ≥ 10 points):

| Entered | Group A (n) | A per 1,000 at 2 years | Group B (n) | B per 1,000 at 2 years | Gap (points) | Log-rank p | Finding |
|---|---|---:|---|---:|---:|---:|---|
| 2021 | bnb (2,972) | 278 | ethereum (2,000) | 473 | 19.47 | < 0.0001 | yes |
| 2022 | bnb (3,088) | 228 | ethereum (1,272) | 410 | 18.21 | < 0.0001 | yes |
| 2023 | ethereum (2,120) | 228 | bnb (1,648) | 180 | 4.81 | 0.7905 | no |
| 2024 | ethereum (1,616) | 337 | solana (1,543) | 338 | 0.1 | 0.0856 | no |
| 2024 | ethereum (1,616) | 337 | bnb (849) | 339 | 0.26 | 0.9426 | no |
| 2024 | solana (1,543) | 338 | bnb (849) | 339 | 0.16 | 0.1114 | no |
| 2025 | solana (1,180) | 436 | bnb (850) | 491 | 5.46 | 0.1504 | no |
| 2025 | solana (1,180) | 436 | ethereum (844) | 465 | 2.94 | 0.3412 | no |
| 2025 | bnb (850) | 491 | ethereum (844) | 465 | 2.52 | 0.6263 | no |

Ever in a monthly ranking, by listing status today (catalogue snapshot 2026-12-05T19:00:50Z):

| Status | Listed | Ever ranked | Never ranked |
|---|---:|---:|---:|
| active | 7,761 | 7,753 | 8 |
| inactive | 1,751 | 1,588 | 163 |
| untracked | 29,907 | 24,669 | 5,238 |

Exits by year of age (all entries): year 1: 13,420 of 34,314 (39.1%); year 2: 5,950 of 18,818 (31.6%); year 3: 2,770 of 10,991 (25.2%); year 4: 1,640 of 6,653 (24.7%); year 5: 1,103 of 4,372 (25.2%); year 6: 430 of 2,638 (16.3%).

Live (2026-12-06, image `298be81-202612061756`, rebuilt on the host: `kira: life table: OK: 34314 assets on the curve, 25779 no longer ranked, median 18 months`; 19,208 pages): `/jadual-hayat/`, `/ms/jadual-hayat/`, `/aset/?id=1513`, `/kaedah/`, `/` and `/indeks/hayat/3.json` HTTP 200; recount of the live `lifetable.json` 0 differences (175 numbers, 243 bodies); browser checks on the live site (Chromium 1440 light and dark, WebKit iPhone 13, WebKit 320 px; life table EN and BM, home EN and BM, BTC static page, BitConnect client page EN and BM, method) 32 of 32 with no horizontal overflow, no clipped text and no console errors. BitConnect (1513): "First ranked 2017-02, last ranked 2018-08: 19 months in the monthly ranking", then its entry year's share still ranked at 19 months.

Tests: `tests/test_lifetable.py` (exit only after 3 missing snapshots, gaps, first snapshot, Kaplan–Meier against the lifelines reference within 1e-6, chain rules, reuse of spells, recount) and `tests/test_site_lifetable.py` (switch off = no page; page, asset lines, life index, method, home H1). All are red on the code before this change: the modules `aktuari.lifetable`, `aktuari.lifetable_compare` and `aktuari.site.pages_lifetable` did not exist.

## Every asset has a page (PK2, ADR 0030; 2026-12-06, snapshot 2026-12-05T19:00:50Z, 1 API call)

Built on the host from the stored snapshot (`state/bina-semula.sh`, 0 credits) with image `7c96748-202612061634`.

| Measure | Before (`2b0ea47`) | After (`7c96748`) |
| --- | --- | --- |
| HTML pages | 19,204 | 19,206 (+ `/aset/` and `/ms/aset/`) |
| Site size | 375 MB | 390 MB (+4.0%; target ≤ +5%) |
| Id index | none | 86 files, 3.6 MB (`/indeks/id/<id // 500>.json`) |
| Untracked assets that open a page | 0 of 29,907 | 29,907 of 29,907 (client-rendered `/aset/?id=<id>`) |

Live checks on https://aktuari.sasateguh.com:

- `GET /aset/?id=1513` and `/ms/aset/?id=1513`: HTTP 200. The page reads BitConnect from `/indeks/id/3.json`
  (`untracked`, added 2017-01-20) and leads with "144 of the 830 assets CoinMarketCap added in 2017 are active today
  (17.3%)"; 357 inactive, 329 untracked (model `census.years`).
- `GET /api/bukti/999999999` (one live call, 0 credits): HTTP 404, reason `unknown_id`; CoinMarketCap answered
  HTTP 400, receipt `01ce0714a639`, 2026-12-06T16:39:20Z. Before: HTTP 502 `cmc_error`.
- PEPE (id 24478): "72 other assets share its quarter, primary tag and chain: 61 active, 11 untracked", the ten
  closest listed with their status, untracked ones linked to the client page.
- Browser run (Chromium 1440 light and dark, WebKit iPhone 13, WebKit 320 px; pages `/aset/?id=1513`,
  `/ms/aset/?id=1513`, `/aset/?id=35737`, `/aset/24478/`, `/ms/aset/24478/`; search to an untracked asset in English
  and Malay): 26 checks, 0 failed (no sideways overflow, no clipped text, no console errors). That run also showed
  "bitconnect" listing BITCONNECT2.0 (symbol match, id 27420) above BitConnect; search now lists an exact name first
  (`6ece9a8`) and the journey checks it. Rerun on image `6ece9a8-202612061644`: 26 checks, 0 failed;
  "bitconnect" lands on `/aset/?id=1513` (BCC, BitConnect) in English and Malay on all three engines.

Unit tests red on the previous code and green now (12): `test_unknown_id_is_a_404_with_its_receipt`,
`test_id_index_holds_every_row_in_its_id_bucket`, `test_similar_assets_share_all_groups_and_have_the_nearest_births`,
`test_similar_statuses_come_from_config_not_from_which_assets_have_a_page`,
`test_untracked_assets_are_counted_per_quarter_and_per_similarity_group`,
`test_fixture_matches_the_model_and_is_brute_force_similar`, `test_index_shards_are_small`,
`test_every_asset_page_leads_with_its_year_added`, `test_search_page_points_to_a_versioned_index_that_exists`,
`test_the_client_page_holds_every_part_it_may_need`,
`test_the_similar_list_counts_every_status_and_links_untracked_peers_to_the_client_page`,
`test_untracked_assets_have_no_static_page_but_are_in_the_id_index`.

## Findings within one year added and shared symbols (PK3, ADR 0029; snapshot 2026-12-05T19:00:50Z, 0 API calls)

Computed by `aktuari kira` from the stored snapshot (no new call; the one `info?symbol=BTC` call is the PK1 receipt
`1951c202b85f`). Rule: chain or tag groups of the same year added, active out of every listed asset, n ≥ 500 each,
Wilson 95% intervals apart, gap ≥ 10 points, largest gap first, one finding per group, at most 5, 2026 left out.
947 pairs checked; 5 pass (listed here by gap; the site shows the chain finding first, ADR 0029):

| Year | Groups | Active / listed | Share (95% CI) | Gap | χ² (1 df) |
|---|---|---|---|---|---|
| 2025 | tag `bnb-chain-ecosystem` / `memes` | 692 / 726 · 42 / 789 | 95.3% (93.5–96.6) · 5.3% (4.0–7.1) | 90.0 | 1,226.03 |
| 2024 | tag `solana-ecosystem` / no tag | 462 / 801 · 112 / 1,917 | 57.7% (54.2–61.1) · 5.8% (4.9–7.0) | 51.8 | 911.22 |
| 2024 | tag `ethereum-ecosystem` / `memes` | 347 / 605 · 118 / 1,384 | 57.4% (53.4–61.2) · 8.5% (7.2–10.1) | 48.8 | 560.34 |
| 2021 | tag `bnb-chain-ecosystem` / no tag | 462 / 1,821 · 94 / 4,986 | 25.4% (23.4–27.4) · 1.9% (1.5–2.3) | 23.5 | 980.82 |
| 2022 | chain Ethereum / no token platform | 169 / 1,189 · 20 / 505 | 14.2% (12.3–16.3) · 4.0% (2.6–6.0) | 10.3 | 37.59 |

The four tag findings may partly reflect how CoinMarketCap gives ecosystem tags (possibly when it starts tracking an
asset); the method page says so. Pairs that do not pass, from the same table: 2021 Ethereum 319 / 2,150 (14.8%)
against BNB 314 / 4,069 (7.7%), a 7.1 point gap; 2020 Ethereum 211 / 1,954 (10.8%) against no token platform
22 / 712 (3.1%), 7.7 points; 2021 no token platform has 492 assets, under 500.

The two inactive-share findings (ADR 0016) move under "Inactive is a label CoinMarketCap used before 2019"
(1,620 of the 1,751 inactive assets were added before 2019): no token platform 1,458 / 1,836 inactive (79.3%)
against Solana 1 / 1,445 (79.3 points; it was 67.8 before the derivatives listings left the group), and no tag
1,719 / 2,535 against `solana-ecosystem` 0 / 1,190 (67.8 points).

Derivatives listings (no `platform`, name ending "(Derivatives)"): 333, of which 327 added in 2026 and 6 in 2025;
313 active, none inactive, 20 untracked.

| Symbols (every listed asset, case ignored) | Value |
|---|---|
| Unique symbols / listed assets | 26,888 / 39,419 |
| Symbols used by 2 or more assets | 5,833 |
| Assets that share their symbol with another | 18,364 (46.6%) |
| Symbols used by 2 or more active assets | 761 |
| Active assets sharing with another active asset | 1,817 of 7,761 (23.4%) |
| Active assets whose symbol any other asset uses | 3,757 |
| Most shared | TRUMP 63 (7 active) · CAT 36 (15) · PEPE 33 (15) · META 27 (7) · BULL 25 (6) · MOON 25 (2) · DOGE 23 (11) |
| BTC / ETH / USDT | 14 (9 active) / 6 (2) / 2 (2); `info?symbol=BTC` answered 14 |

All of these equal the count made from the published search index of the same snapshot.

Recount from the raw responses (`tools/recompute.py`, which now calls `tools/recompute_years.py`): 5,568 of 5,568
bodies match their receipts; 1,859 numbers compared (year groups, the five year findings, their selection, the symbol
counts, and everything it compared before), 8 findings; 0 differences.
The same recount on the model the live site was rebuilt from (image `398cec8`): 0 differences. `tools/receipt_links.py`
on the live build: 4 finding pages, 176 numbers, 168 linked to receipts, 8 confidence levels, 0 unlinked.
Live checks: `/` heading "Ethereum 14.2% against No token platform 4.0%: active today, of the assets added in 2022",
no inactive share in the opening; `/simbol/` and `/ms/simbol/` HTTP 200 with the counts above; `/aset/24478/`
(PEPE) "32 other listed assets use the symbol PEPE, 14 of them active"; `/kaedah/` without "no lifetime to draw";
`meta-awam` LULUS. Browser checks (`e2e/shots.py https://aktuari.sasateguh.com --require-live-proof --symbol PEPE`, which
now includes `/simbol/`): 119 checks, 0 failed, Chromium 1440 light and dark, WebKit iPhone 13 and WebKit 320 px, English
and Malay; no horizontal overflow, 0 console errors.


## Monthly rankings since 2013 (PK1, 2026-12-06, 13:18–13:31 and 13:46–13:47 UTC, Startup plan key)

Command: `python -m aktuari ambil --rankings --probe`, then `python -m aktuari ambil --rankings` twice (ADR 0028), on the
host, into the rankings store of the live data folder; numbers from `python3 tools/rankings_report.py`, which counts
rows from the stored bodies after checking each SHA-256.

- Probe `date=2022-01-01&limit=5000&start=5001`: HTTP 200, 3,642 rows, 37 credits (receipt `4e64ad25340c`). `start`
  pages exist, so `api.rankings.paginate` is true and each date is read to its last page.
- First run (13:18–13:31) stopped a date at the first short page. That was wrong for 5 dates: 2023-05-01, 2023-09-01
  and 2023-11-01 answered `start=1` with 4,998 rows and 2023-08-01 with 4,999, each with highest `cmc_rank` 5,000;
  2024-08-01 answered `start=5001` with 4,000 rows whose highest rank is 10,070. The stop rule now ends a date only on
  an empty page or a short page whose highest rank is below `start + 4,999`. The second run (13:46–13:47) sent the 5
  missing pages: 4,420, 4,846, 4,299 and 3,816 rows for the four 2023 dates (176 credits in all), and
  `2024-08-01 start=10001` came back empty (HTTP 200, 0 rows, 0 credits), so that date holds 9,000 rows although its
  ranks reach 10,070: CMC's ranks there are not contiguous (the first 5,000 rows reach rank 5,667).
- Dates fetched: 164 of 164 (2013-05-01 to 2026-12-01), none refused. Pages: 243 calls, all HTTP 200 (97 dates in one
  page, 55 in two, 12 in three; none reached `max_pages_per_date` 4). Rows in all: 736,800.
- Credits from the receipts: 7,445 for `listings/historical` (probe 37 + first run 7,232 + second run 176) and 1 for
  the info check, 7,446 in all, below `credit_cap` 15,000. `/v1/key/info` before the first run 2,030 used this month,
  after 9,263: a difference of 7,233, equal to that run's receipts (7,232 + 1); the probe came before the first key
  info call. Second run: 9,263 before, 9,439 after, a difference of 176, equal to its receipts.
- Info check `GET /v2/cryptocurrency/info?symbol=BTC`: HTTP 200, 1 credit, receipt `1951c202b85f`; it answers 14
  records for the symbol BTC.
- No answer carries `status.total_count` (checked on every body's `status` keys), so the number of rows on a date is
  only known by paging until a short page. Noted for FEEDBACK.md.
- Tests: `tests/test_rankings.py` (17 tests: the 164 dates, paging by `start`, the credit cap counted from stored
  receipts, resuming after a failed call, refused dates, the probe, the dry run, the report, and that the main store
  is not touched). The 3 stop-rule tests (a short page that reaches its last rank, a page whose ranks pass it, a row
  left out of a page) fail on the first run's code, which ended a date at any short page.

Rows per monthly snapshot (pages in brackets when more than one):

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2013 | – | – | – | – | 7 | 14 | 25 | 46 | 49 | 36 | 33 | 42 |
| 2014 | 69 | 83 | 136 | 207 | 245 | 299 | 348 | 382 | 445 | 476 | 526 | 534 |
| 2015 | 533 | 514 | 534 | 553 | 553 | 569 | 588 | 579 | 582 | 599 | 566 | 578 |
| 2016 | 573 | 515 | 533 | 541 | 579 | 618 | 608 | 616 | 655 | 650 | 668 | 659 |
| 2017 | 636 | 689 | 697 | 763 | 792 | 836 | 880 | 986 | 1,068 | 1,111 | 1,208 | 1,279 |
| 2018 | 1,365 | 1,494 | 1,522 | 1,557 | 1,575 | 1,597 | 1,573 | 1,669 | 1,849 | 1,925 | 2,094 | 2,073 |
| 2019 | 2,076 | 2,127 | 2,097 | 2,138 | 2,145 | 2,215 | 2,254 | 2,299 | 2,341 | 2,391 | 2,355 | 2,371 |
| 2020 | 2,400 | 2,389 | 2,416 | 2,493 | 2,553 | 2,639 | 2,731 | 2,832 | 3,244 | 3,511 | 3,558 | 3,684 |
| 2021 | 4,078 | 3,985 | 4,212 | 4,570 | 4,914 | 5,456 (2) | 5,504 (2) | 5,872 (2) | 6,299 (2) | 6,929 (2) | 6,943 (2) | 7,882 (2) |
| 2022 | 8,642 (2) | 9,309 (2) | 9,503 (2) | 9,853 (2) | 10,081 (3) | 10,060 (3) | 9,977 (2) | 9,906 (2) | 9,618 (2) | 9,460 (2) | 9,286 (2) | 8,959 (2) |
| 2023 | 8,855 (2) | 8,880 (2) | 8,991 (2) | 8,840 (2) | 9,418 (2) | 10,316 (3) | 10,309 (3) | 9,845 (2) | 9,297 (2) | 9,025 (2) | 8,814 (2) | 8,842 (2) |
| 2024 | 8,961 (2) | 8,836 (2) | 8,895 (2) | 9,385 (2) | 9,860 (2) | 10,071 (3) | 10,114 (3) | 9,000 (3) | 9,966 (2) | 9,838 (2) | 9,911 (2) | 10,264 (3) |
| 2025 | 10,497 (3) | 10,805 (3) | 10,836 (3) | 10,404 (3) | 9,753 (2) | 9,730 (2) | 9,492 (2) | 9,460 (2) | 9,482 (2) | 9,489 (2) | 9,350 (2) | 9,075 (2) |
| 2026 | 8,890 (2) | 8,954 (2) | 8,717 (2) | 8,520 (2) | 8,476 (2) | 8,260 (2) | 8,121 (2) | 8,106 (2) | 8,108 (2) | 8,147 (2) | 8,052 (2) | 7,783 (2) |

## Basic plan after close: dry run, December credits, cached live call (2026-12-05, 21:30 UTC)

Event access ends when submissions close (2026-12-09T23:59Z) and the key falls back to the free Basic plan, 15,000
credits a month, while judging runs to 25 December and results come on 30 December.

Dry run: `python -m aktuari ambil --mode basic --dry-run` in the deployed image `15a405e`, live data folder mounted
read-only, no network. Snapshot 2026-12-05T19:00:50Z.

| Measure | Value |
|---|---|
| Planned calls | 12: `key/info` before and after, `map` 9 pages (active 7,761 · inactive 1,751 · untracked 29,907), `listings/latest` 1 |
| Estimated credits | 10 (simulated; `map` priced at 1 a page, measured 0) |
| `info` ids wanted · historical dates wanted | 0 · 0 (the snapshot compared with itself) |

December credits, summed from `credit_count` in the stored receipts (daily refresh and live-call stores):

| Period | Calls behind it | Credits |
|---|---|---|
| 1–5 Dec, measured | daily refreshes 396, 397, 396, 396, 396; live calls 6 | 1,987 (`/v1/key/info` at 19:14 UTC reported 1,985 used, before 2 more live calls) |
| 6–9 Dec, projected | 4 full refreshes at the highest December day, 397 | 1,588 |
| Used at close | | 3,575 |
| 10–31 Dec, ceiling | 22 Basic refreshes at `refresh.basic_daily_credit_budget` 300 | 6,600 |
| December ceiling | assuming the event's use counts against the Basic month | 10,175 of 15,000 (4,825 left) |

The budget of 300 a day fits, so it stays. The live call was the open risk: with its floor at 2,000 remaining
credits, visitors could spend the month down to 2,000 and starve the remaining refreshes. `proof.shutdown_below_monthly_credits`
is now 7,000, above the 6,600 the Basic refreshes can need (ADR 0027). `refresh.uptime_monitor_until` is now
2026-12-30T23:59:00Z, the day of the results.

Cached live call: when the floor, a per-minute limit or a CoinMarketCap error (such as HTTP 429) stops a call, the
reply is the last answer for that id, labelled `source: cached` with the reason. That answer was held in memory only,
so after the daily restart every refused call was an error page. It now falls back to the newest successful receipt
for that id in the live-call store, checked against its SHA-256. The asset page says in words whether the reply is
live or cached, its age and why no call was made. `tests/test_proof.py`
(`test_credit_floor_after_restart_answers_from_the_store`, `test_cmc_429_after_restart_answers_from_the_store`) fail
when the store fallback is removed and pass with it.

On the live site after deploy (image `16bc9d3`, site rebuilt from the 5 December snapshot): `/aset/1/` clicked in
WebKit (iPhone 13 and 320 px wide, English and Malay). The first click read "Live answer: CoinMarketCap replied HTTP
200; credits charged for this call: 1."; the next three read the cached answer with its reason (same id within 15
minutes). No horizontal overflow, no script errors.

## README numbers at release 3 (snapshot 2026-12-06T19:00:53Z)

The nightly refresh of 6 December 2026 (19:00 UTC cron, image `298be81`) on the live server, the same snapshot the v3
demo video shows. Source: the live `model.json` (`census`, `share`, `year_findings`, `symbols`, `fate_finding`),
`lifetable.json`, `catalogue.json` and the refresh log. README "Where it stands today", README.ms, FEEDBACK.md and the
test table quote these numbers.

| Measure | Value |
|---|---|
| Refresh | first call 19:00:51 UTC, new site live 19:16:17 UTC: 15 min; 19,198 pages |
| Calls and credits | 407 calls, 396 credits (`/v1/key/info` used today 7,454 → 7,850, the day of the rankings fetch) |
| `map` | active 7,756 · inactive 1,751 · untracked 29,913 = 39,420 ids |
| Census, active out of all listed | 7,756 of 39,420 = 19.7 % (95 % Wilson interval 19.3–20.1 %) |
| By year added | 2014–2023: 7.4 % (2014) to 17.3 % (2017) active; 2021: 911 of 7,963 (11.4 %); 2026: 1,797 of 3,543 (50.7 %) |
| Era split | 1,620 of 1,751 inactive added before 2019; 28,481 of 29,913 untracked added in 2019 or later |
| Inactive share, active + inactive | 1,751 of 9,507 = 18.4 % (95 % Wilson interval 17.7–19.2 %) |
| Groups with a share (n ≥ 100) | 32 of 56 quarters, 9 of 12 tags, 10 of 11 chains |
| Findings in one year added (ADR 0029) | 5; 2022 Ethereum 14.1 % (168 of 1,189) vs no token platform 4.0 % (20 of 505) |
| Life table (`lifetable.json` `all`) | 398 per 1,000 still ranked at 2 years (393–404); 34,314 on the curve; median 18 months; 2018 entries 760, 2023 entries 256 |
| Life table chain findings | 2021 Ethereum 473 vs BNB 278 per 1,000 at 2 years; 2022 410 vs 228; log-rank p < 0.0001 |
| Untracked, ever ranked | 24,674 of 29,913 in a monthly ranking at least once, 5,239 never |
| Symbols | 18,365 of 39,420 share a symbol; 5,833 shared symbols; 1,817 of 7,756 active share one with another active asset; `BTC` 14 assets, 9 active; `PEPE` 33, 15 active, 18 untracked |
| "(Derivatives)" listings with no platform | 333: 327 added in 2026, 6 in 2025; 313 active |
| Fate table | top 100 of 2014-07-01: 30 active, 47 inactive, 21 untracked, 2 no longer listed, 6 still in the top 100; top 100 of 2020-01-01: 75 active, 0 inactive, 25 untracked; no top 100 from 2019-01-01 on holds an inactive asset |
| Recount (`tools/recompute.py` on the live store, 20:00 UTC) | 5,963 of 5,963 bodies match their receipts; 1,859 numbers, 8 findings, 0 differences |
| Life table recount (`tools/recompute_lifetable.py` on the live store) | 243 bodies match their receipts; 175 numbers, 0 differences |
| Receipt links (`tools/receipt_links.py` on the live site folder) | 4 finding pages, 176 numbers: 168 linked, 8 confidence levels, 0 unlinked; 4 charts, 0 without a receipts link |
| Unit suite (`make check` in the working tree on the shared build host) | 378 tests, OK; the sample site builds in the same run (first run 377 of 378: the new FEEDBACK.md item lacked its `curl` line, added) |

## README numbers at release 2 (snapshot 2026-12-05T19:00:50Z)

The nightly refresh of 5 December 2026 (19:00 UTC cron, image `d234670`) on the live server; the site was rebuilt
from the same snapshot with image `16bc9d3`. Source: the live `model.json` (`census`, `share`, `findings`, `fate`,
`fate_finding`), `catalogue.json` and the refresh log. The README section "Where it stands today" and the test table
quote these numbers.

| Measure | Value |
|---|---|
| Refresh | first call 19:00:50 UTC, new site live 19:16:02 UTC: 15 min |
| Calls and credits (`/v1/key/info` used today, before → after) | 407 calls, 396 credits; 3 → 399 |
| `map` | active 7,761 · inactive 1,751 · untracked 29,907 = 39,419 ids; `info` 39,419 requested, 39,419 received |
| Census, active out of all listed | 7,761 of 39,419 = 19.7 % (95 % Wilson interval 19.3–20.1 %) |
| By year added | 2014–2023: 7.4 % (2014) to 17.3 % (2017) active; 2021: 911 of 7,963 (11.4 %); 2026: 1,798 of 3,542 (50.8 %) |
| Era split | 1,620 of 1,751 inactive added before 2019; 28,475 of 29,907 untracked added in 2019 or later |
| Inactive share, active + inactive | 1,751 of 9,512 = 18.4 % (95 % Wilson interval 17.6–19.2 %) |
| Groups with a share (n ≥ 100) | 32 of 56 quarters, 9 of 12 tags, 9 of 10 chains |
| Findings | native 67.8 % (1,458 of 2,149) vs Solana 0.1 % (1 of 1,445); no tag 67.8 % (1,719 of 2,535) vs `solana-ecosystem` 0.0 % (0 of 1,190) |
| Fate table | 37 dates; top 100 of 2014-07-01: 30 active, 47 inactive, 21 untracked, 2 no longer listed, 6 still in the top 100; top 100 of 2020-01-01: 75 active, 0 inactive, 25 untracked; no top 100 from 2019-01-01 on holds an inactive asset |
| Symbol exactly `PEPE` | 33 assets: 15 active, 18 untracked |
| Pages built | 19,200 |
| Recount (`tools/recompute.py` on the live store, 22:30 UTC) | 5,568 of 5,568 bodies match their receipts; 535 numbers, 3 findings, 0 differences |
| Receipt links (`tools/receipt_links.py` on the live site) | 4 finding pages, 176 numbers: 168 linked, 8 confidence levels, 0 unlinked; 4 charts, 0 without a receipts link |
| Unit suite (`make check` in the working tree on the shared build host, 22:20 UTC) | 320 tests, OK, 129 s; the sample site builds in the same run |

## Census: three listing statuses by year added (2026-12-05, snapshots 2026-12-04T19:00:40Z and 2026-12-05T19:00:50Z)

What: `model["census"]` (ADR 0025) computed with the new code from a copy of the live store (`aktuari.compute` on
the 4 December snapshot, 5,173 stored responses), then recounted from the raw bodies with `tools/recompute.py`. The
inactive share and the findings computed from the same copy are identical to the published model. The census is on
the home page and `/kohort/` (since `d234670`), and on asset pages, `/kaedah/` and both finding pages (since
`8b63370`, see the last part of this section).

- Listed assets: **39,418**. Active **7,760**, inactive **1,751**, untracked **29,907**; no asset without
  `date_added`, no asset under another status.
- Active out of all listed: **19.7 %** (95 % Wilson interval 19.3–20.1 %).
- Assets added 2014–2023: 2,894 active of 26,607 (10.9 %).
- Recount: 5,173 of 5,173 bodies match their receipts; 535 numbers compared (437 before the census), 0 differences.
- Offline gate: `make check` 305 tests OK (2 min 45 s on the shared build host).

| Year added | Active | Inactive | Untracked | Total | Active / total (95 % CI) | Inactive / (active + inactive) |
|---|---|---|---|---|---|---|
| 2010 | 1 | 0 | 0 | 1 | — (n < 100) | 0.0 % |
| 2013 | 22 | 39 | 20 | 81 | — (n < 100) | 63.9 % |
| 2014 | 50 | 543 | 83 | 676 | 7.4 % (5.7–9.6) | 91.6 % |
| 2015 | 37 | 279 | 43 | 359 | 10.3 % (7.6–13.9) | 88.3 % |
| 2016 | 54 | 241 | 57 | 352 | 15.3 % (12.0–19.5) | 81.7 % |
| 2017 | 144 | 357 | 329 | 830 | 17.3 % (14.9–20.1) | 71.3 % |
| 2018 | 155 | 161 | 900 | 1,216 | 12.7 % (11.0–14.7) | 50.9 % |
| 2019 | 145 | 32 | 1,158 | 1,335 | 10.9 % (9.3–12.6) | 18.1 % |
| 2020 | 343 | 47 | 2,609 | 2,999 | 11.4 % (10.3–12.6) | 12.1 % |
| 2021 | 909 | 27 | 7,027 | 7,963 | 11.4 % (10.7–12.1) | 2.9 % |
| 2022 | 502 | 3 | 5,263 | 5,768 | 8.7 % (8.0–9.5) | 0.6 % |
| 2023 | 555 | 1 | 4,553 | 5,109 | 10.9 % (10.0–11.7) | 0.2 % |
| 2024 | 1,474 | 4 | 4,074 | 5,552 | 26.5 % (25.4–27.7) | 0.3 % |
| 2025 | 1,572 | 5 | 2,059 | 3,636 | 43.2 % (41.6–44.9) | 0.3 % |
| 2026 | 1,797 | 12 | 1,732 | 3,541 | 50.7 % (49.1–52.4) | 0.7 % |
| **All** | 7,760 | 1,751 | 29,907 | 39,418 | **19.7 % (19.3–20.1)** | 18.4 % |

Against the independent count made from the published search index on 5 December (same snapshot): every count
for 2014–2026 and every total is the same; the difference is 0. Years 2010 and 2013 (82 assets) were not in that
count and fall below the 100-asset floor for a share (`census.min_n_per_year`).

New tests, red on the previous code (`git archive HEAD` plus only the new tests and config: 8 errors) and green
now: `CensusTest` in `tests/test_share.py` (7 tests: counts by status, years and the size floor, untracked kept
apart from inactive, an unknown status set aside, the year field tied to `share.birth_field`, the shape check, the
model carrying the census) and `test_the_census_is_recounted` in `tests/test_recompute.py`.

Next day's snapshot (2026-12-05T19:00:50Z, daily refresh with 0 code change): 39,419 listed, active 7,761,
inactive 1,751, untracked 29,907. Against the table above: one more active asset, every other count the same. The
era split is unchanged: 1,620 of the 1,751 inactive assets were added before 2019 and 28,475 of the 29,907 untracked
assets in 2019 or later; of the top 100 on 2020-01-01, 0 are inactive today and 25 untracked (the numbers in
`FEEDBACK.md`, "Inactive or untracked depends on when the asset was added").

Asset pages, method and findings (`8b63370`, live image `8b63370-202612051917`, site rebuilt from the 5 December
snapshot): the quarter row of an asset's group table adds the untracked assets of that quarter, and the similar
list states how many untracked assets share all three groups. Live example, PEPE (CMC id 22454, PepePAD, added
2022-10-31): quarter 2022 Q4 counts 113 assets (1 inactive, 0.9 %) "plus 807 untracked, not counted"; 5 untracked
assets share its quarter, tag and chain. `/kaedah/` defines the census and states the era split; both finding pages
add a "Left out" line with the same counts, each number linked to the receipts. New tests, red on the previous code
(1 failure, 3 errors) and green now: `test_untracked_assets_are_counted_per_quarter_and_per_similarity_group`
(`tests/test_catalogue.py`), `test_the_quarter_row_counts_the_untracked_assets_of_that_quarter` and
`test_the_similar_list_says_how_many_untracked_assets_share_its_groups` (`tests/test_site_assets.py`),
`test_method_and_finding_pages_state_the_era_split` (`tests/test_site.py`). Offline gate: `make check` 314 tests OK.
Browser check on the live site (asset page EN and MS, `/kaedah/`, one finding page; WebKit iPhone 13, WebKit at
320 px, Chromium 1440): 12 page loads, 0 horizontal overflow, 0 page errors; the untracked note is on both asset
pages at every width. The full `e2e/shots.py` run was stopped by its 20-minute limit on the shared host (load
average 46) and is not counted here.

## Numbered headline and receipts page weight (2026-12-05, snapshot 2026-12-04T19:00:40Z)

What: the home page `<h1>` is now the census count, the 60-second check ends on the live call, and the receipts page
lists the newest `receipts.rows_per_endpoint` (25) calls per endpoint plus every call another page links to, with
every call in `/data/receipts.csv` (ADR 0026). Measured on a build of the real snapshot on the build host
(`python -m aktuari bina`, 19,198 pages), against the live page before the change.

| Receipts page | Before (live, 2026-12-05 20:20 UTC) | After (real build, same calls) |
| --- | --- | --- |
| HTML | 7,195,700 bytes | 74,955 bytes |
| Compressed (gzip) | 1,679,231 bytes | 12,989 bytes |
| Elements | 122,730 | 1,820 |
| Call rows on the page | 5,173 | 72 (25 info, 37 listings/historical: 25 newest plus the 36 the fate table links to, 9 map, 1 listings/latest) |
| WebKit, iPhone 13 profile, load event (3 loads) | 16.4 s, 28.5 s, 32.8 s (shared host, load average about 15) | 0.37 s, 0.43 s, 0.42 s (live, 20:50 UTC, load average about 26) |

Live after deploy (image `15a405e-202612052037`, site rebuilt from the 2026-12-05T19:00:50Z snapshot with no new
calls): `/resit/` 74,968 bytes, 13,478 compressed, 1,820 elements, 72 call rows of 5,568; all 37 receipt links on
`/nasib/` land on a row; `tools/receipt_links.py` 176 numbers, 0 unlinked; headline "7,761 of the 39,419 assets
CoinMarketCap lists are active today" (BM "7,761 daripada 39,419 aset …"); fifth step links to `/aset/1/#a-proof`.

`/data/receipts.csv` on the real build: 5,173 rows, 3,730,743 bytes (live: 5,568 rows, 4,017,393 bytes), the page's columns plus `used`; call metadata only, no response
body and no key. Headline on the real build: "7,760 of the 39,418 assets CoinMarketCap lists are active today", both
numbers linked to the receipts; the document title carries the same sentence without links.

Tests that fail on the code before the change (1 error, 2 failures):
`test_receipts_page_lists_the_newest_calls_and_the_csv_holds_every_call` (`tests/test_site.py`),
`test_home_opens_with_the_active_count_as_its_headline_then_the_rest` and
`test_the_60_second_check_ends_with_the_live_call` (`tests/test_site_home.py`); `tests/test_history.py` now also
checks that a fate row's receipt stays on the page with one call per endpoint. Offline gate: `make check` 316 tests
OK. Full `e2e/shots.py` on the real build (Chromium 1440 light and dark, WebKit iPhone 13, WebKit at 320 px, EN and
MS): 110 checks, 0 failed, 0 horizontal overflow; the headline wraps to five lines on the phone and at 320 px. The
same run on the live site with `--require-live-proof`: 113 checks, 0 failed (proof button HTTP 200 at every width).

## J3: the numbers in the README at release (snapshot 2026-12-02T19:00:40Z)

The nightly refresh of 2 December 2026 (19:00 UTC cron, image `129a346`) on the live server. Source: the built
`model.json` (`counts`, `share.overall`, `share.groups`, `findings`, `fate`, `fate_finding`) and the refresh log.

| Measure | Value |
|---|---|
| Refresh | first call 19:00:40 UTC, new site live 19:15:47 UTC: 15 min |
| Calls and credits (`/v1/key/info` used today, before → after) | 408 calls; 0 → 397 credits |
| `map` | active 7,774 · inactive 1,751 · untracked 29,883 = 39,408 ids; `info` 39,408 requested, 39,408 received |
| `date_added` | 9,525 of 9,525 active + inactive assets (`no_birth` 0) |
| Inactive share, all tracked assets | 1,751 of 9,525 = 18.4 % (95 % Wilson interval 17.6–19.2 %) |
| Groups with a share (n ≥ 100) | 32 of 56 quarters, 9 of 12 tags, 9 of 10 chains |
| Findings | native 67.8 % (1,458 of 2,149) vs Solana 0.1 % (1 of 1,449), χ² 1649.1; no tag 67.7 % (1,719 of 2,539) vs `solana-ecosystem` 0.0 % (0 of 1,195), χ² 1499.3 |
| Fate table | 37 dates (one new: 2026-12-01); top 100 of 2014-07-01: 30 active, 47 inactive, 21 untracked, 2 no longer listed, 6 still in the top 100 |
| Pages built | 19,226 |
| Unit suite in a clean copy of the release commit (`git archive`, 3 December) | 296 tests, OK, 109 s; the sample site builds in the same run |

Against the first real build (F1b, 23 November): 58 more assets, 1 more inactive, 115 fewer active + inactive
assets, the headline share up 0.2 points. The demo video was recorded on 23 November and shows the F1b numbers.

## H3 and H4: offline check and live site at release (2026-12-03, 12:21–12:45 UTC)

Release commit `45bc946` (tag `v1.0.0`). The live site served the snapshot of 2026-12-02T19:00:40Z (see J3 above).
Load average on the shared build host was 26–37 during these runs.

| Measure | Value |
|---|---|
| H3: `make check` on the remote runner (`.depot/workflows/gerbang.yml`, `scripts/gerbang-ujian.sh`) | 296 tests, OK, ruff clean, sample site built (9,364 pages); 11 s for the whole check |
| H4: 9 main pages (`/`, `/ms/`, `/cari/`, `/kaedah/`, `/resit/`, `/maklum-balas/`, `/dapatan/`, `/kohort/`, `/nasib/`) with `curl` from the host | HTTP 200 on all 9; `/` `Cache-Control: no-cache, no-transform` |
| H4: time to first byte on `/`, 20 requests, 12:21 UTC | p50 398 ms, p95 827 ms, max 890 ms (target p95 < 500 ms: not met) |
| H4: the same, again at 12:32 UTC | p50 276 ms, p95 413 ms, max 485 ms (met) |
| H4: browser checks on the live site (`e2e/shots.py https://aktuari.sasateguh.com --require-live-proof --symbol PEPE`) | 113 checks, 0 failed: Chromium 1440 light and dark, WebKit iPhone 13, WebKit 320 px, English and Malay; no horizontal overflow, 0 console errors |

The two time-to-first-byte runs differ by a factor of two with no change to the site; the host is shared with other
services, so one run of 20 requests is not a stable p95.

## F1: full history on the Startup plan and the fate finding (2026-11-27, 00:30–00:45 UTC)

The key's plan, from the stored `/v1/key/info` answers: `credit_limit_monthly` 15,000 (Basic) up to 2026-11-23 19:13 UTC,
450,000 (Startup) from 2026-11-24 19:00 UTC (receipt `7faffc33bfa3`) on. ADR 0018 lifts the plan window.

Commands: `aktuari ambil --history-only` with `plan_history_months` null, in the deployed image `52ef38a` on the live
store; then `kira` and `bina` in the image `4b8d21b` (0 credits). Today's catalogue: snapshot 2026-11-26T19:00:25Z.

| Measure | Result |
|---|---|
| `listings/historical` calls | 24 (1 January and 1 July, 2014-01-01 to 2025-07-01), 24 HTTP 200, 0 refused |
| Credits | 24 (`/v1/key/info` credits used today 0 before, 24 after; receipt `c07a764b06c5`) |
| Fate table | 36 dates from 2014-01-01; CoinMarketCap ranked 69 assets on 2014-01-01, 100 on every later date |
| Fate finding (oldest date with at least 100 ranked assets) | 2014-07-01: 30 active, 47 inactive on CoinMarketCap, 21 untracked, 2 not in today's catalogue; 6 still in the top 100 |
| Inactive today, by top 100 | 2014-01-01 26 of 69; 2015-01-01 45; 2016-01-01 25; 2017-01-01 15; 2018-01-01 4; 2018-07-01 1; 0 from 2019-01-01 |
| Still in today's top 100 | 2014-07-01 6; 2016-01-01 9; 2018-01-01 17; 2020-01-01 28; 2022-01-01 43; 2024-01-01 54; 2026-11-01 96 |
| Share findings | 2, unchanged (native vs Solana, no tag vs `solana-ecosystem`) |
| Recount (`tools/recompute.py`, live store read-only) | 2,016 of 2,016 bodies match their receipts; 437 numbers compared, 3 findings; 0 differences |
| Receipt links (`tools/receipt_links.py`, live build) | 4 finding pages; 144 numbers: 136 linked, 8 confidence levels, 0 unlinked; 4 of 4 charts link receipts |
| Live pages (WebKit iPhone 13 and Chromium 320 px; `/dapatan/`, `/nasib/#fate-finding`, `/`, EN and MS) | no horizontal overflow, 0 console errors |
| Link preview check on `/` | pass, og:image 82 KB |

## J3: Basic-mode dry run (H5, simulated) and link previews (2026-11-23, 18:23 UTC)

H5 command: `python -m aktuari ambil --mode basic --dry-run` in the deployed image `74da0bf`, with the live data folder
mounted read-only and no network (`docker run --network none … -v state/data:/app/data:ro`). A dry run sends nothing:
it plans the calls from the stored snapshot (`2026-11-23T13:48:23Z`) and prices them with the `api.credits` rules.

| Measure | Value |
|---|---|
| Planned calls | 12: `key/info` before and after, `map` 9 pages (active 7,890 · inactive 1,750 · untracked 29,710), `listings/latest` 1 |
| Estimated credits | 10 (label: simulated); `map` is priced at 1 credit a page here, while every keyed `map` call so far reported `credit_count` 0 (K1) |
| `info` ids wanted | 0: the dry run compares the snapshot with itself, so no id is new or changed. A real day adds 1 credit per 100 new or changed ids, inside `refresh.basic_daily_credit_budget` 300 |
| `listings/historical` dates wanted | 0: all 12 monthly dates in the plan's window are stored (F1c); a new month adds 1 credit |
| Same dry run on the 09:30 snapshot in the working folder (no history stored yet) | 24 calls, 22 credits, of which 12 for the monthly history |

Link previews (PRD §8 M5–M8): every page now carries `og:title`, `og:description`, `og:url`, `og:locale`, `og:image`
(1,200 × 630 PNG, 84,043 B, a screenshot of the live home page made by `tools/social_assets.py`) and
`twitter:card` `summary_large_image`; `/favicon.ico` holds 16, 32 and 48 px renders of `brand/logo.svg`.
`tests/test_social.py` checks the tags on every built page and the files they name.

Found while checking this on the live site: `/favicon.ico` stayed 404 through Cloudflare after the file was deployed
(origin 200), because the server sent its asset `Cache-Control` on error replies too and the CDN kept the 404 (`age`
1,242 s, `cf-cache-status: HIT`). Error replies now carry `server.error_cache_control` (`no-store`);
`test_missing_files_are_not_cached` fails on the old server and passes on the new one.

## Demo video (v3, 2026-12-06, live site captured 19:19–19:30 UTC, snapshot 2026-12-06T19:00:53Z)

The video is built from browser captures of the live site (Chromium, 1920 × 1080 at device scale 2, reduced motion so
charts are captured in their final state), animated with Hyperframes, with narration and burned-in English captions.
Version 3 replaces the 2026-12-05 cut: it keeps the PEPE opening, the three statuses, the census, the chart by year
added, the live call and the receipts; it drops the line "of the assets added this year, about half already are not"
(most of those are listings without market data from the start, not assets that stopped) and the 2019 label and top 100
scenes; it adds the symbol BTC, the life table from the monthly rankings, the ranking history of the untracked assets,
a search for BitConnect, and a closing line on what a reader can do with it. Every number shown or spoken:

| On screen | Value | Source |
|---|---|---|
| Assets with the symbol exactly `PEPE` | 33: 15 active, 18 untracked, 0 inactive | `catalogue.json` of the snapshot, `symbol == "PEPE"` |
| Assets with the symbol exactly `BTC` | 14: 9 active, 5 untracked | `catalogue.json`, `symbol == "BTC"`; `/simbol/` |
| Search `PEPE` (prefix) | 254 assets start with "PEPE", first 40 shown | the search page, as captured |
| Three statuses | active, inactive, untracked, from `/v1/cryptocurrency/map` | `/kaedah/` |
| Census | 39,420 listed, 7,756 active, 19.7% (95% CI 19.3–20.1%) | `model.json` `census.overall` |
| By year added, 2014 to 2023 | share active 7.4% (2014) to 17.3% (2017); every year below 20% | `model.json` `census.years` |
| Life table | of every 1,000 assets that entered the monthly ranking, 398 still ranked 2 years later (95% CI 393–404); 34,314 entered 2013-06 to 2026-12; median 18 months | `lifetable.json` `all`; `/jadual-hayat/` (rankings section above) |
| Untracked today, ever ranked | 29,913 untracked: 24,674 were in a monthly ranking at least once, 5,239 never | `lifetable.json` `status.untracked` |
| BitConnect (id 1513) | search "bitconnect" → `/aset/?id=1513`; first ranked 2017-02, last ranked 2018-08, 19 months; added in 2017: 144 of 830 active today (17.3%) | the asset page, as captured |
| Live proof call for id 1513 | HTTP 200, 1 credit, source `live`, fetched 2026-12-06T19:19:18Z | the asset page's proof button, as captured; receipt `7283520055fd` |
| Stored responses | 5,963 (5,963 calls, 5,954 credits) | `/resit/`, as captured |

Measured on the final file (1920 × 1080, 30 fps, H.264 + AAC):

| Measure | Value |
|---|---|
| Length | 100.0 s video, 99.989 s audio (V3 limit ± 0.5 s); storyboard target 95–110 s |
| Loudness | −16.5 LUFS integrated (target −16 to −17), true peak −3.5 dBTP (limit −1.5); before the loudness pass −14.2 LUFS |
| Frame 0 | the sentence "33 assets in CoinMarketCap's catalogue use the symbol PEPE." and the 33 entries; the live site appears at 10.4 s (target ≤ 12 s) |
| Captions | 31 burned-in caption groups (the opening and the end card are on screen as text) and a matching `.srt` of 41 entries; "about half" appears 0 times |
| Transcript of the final audio (speech-to-text) | matches the script word for word except names and spelling: "Aktuari" is heard as "Actuary", "PEPE" as "PP", "catalogue" written "catalog" |
| Render | 5 min 21 s in a remote sandbox (software GL, screenshot capture); loudness pass on the build host |

The 2026-12-05 cut (v2, 99.0 s, https://youtu.be/RdXUwBI_8-E) was the one linked until release 1.1.20; it does not
show the life table. Since then the README and the submission link v4. Both cuts are kept off the repository with their sources.

## F1d: recount from the raw responses (H7) and receipt links on finding pages (H6) (2026-11-23, 16:20–16:40 UTC)

Snapshot `2026-11-23T13:48:23Z` on the live store. H7 command: `python tools/recompute.py --model state/data/model.json
--database state/data/aktuari.sqlite --raw-dir state/data/mentah` on the build host. H6 command:
`python tools/receipt_links.py <site>` on the real build made by image `74da0bf` (`aktuari bina` only, no API call).

| Measure | Value |
|---|---|
| Raw bodies named by the model (`source.data_receipts`) | 416; 416 found, 416 match their receipt's SHA-256 |
| Numbers recounted with separate code (statuses, excluded, undated, overall share and all 78 groups (50 with a share) with Wilson bounds, both findings' sides, gap, χ² and rule) | 429 compared, **0 differences** (target 0) |
| Recount time | 9.7 s wall on the build host |
| Finding pages checked (2 findings × English and Malay) | 4 |
| Numbers on those pages outside charts | 132: 124 linked to the receipts page, 8 are the "95%" of "95% CI" (a definition, not a measurement), **0 unlinked** (H6 target 100 %) |
| Charts with a receipts link in the caption | 4 of 4 |
| Same check on the build before this change | the snapshot date and the degrees of freedom were plain text and no chart caption linked the receipts |
| "Computed from" on a finding page | `/v1/cryptocurrency/map` 9 responses, `/v2/cryptocurrency/info` 394 responses, each a link to its calls |
| Layout, WebKit iPhone 13 and Chromium 320 px, an English and a Malay finding page after scrolling | no horizontal overflow (390/390, 320/320), 0 console errors |
| Unit suite in a clean copy | 254 tests, OK, 213 s on the build host under load |
| Findings | still 2; H7 asks for at least 3 and the rule was not changed to reach it (F1a) |

## F1b: first real build on the live site (2026-11-23, 13:48–14:03 UTC)

Command: `bash deploy/refresh.sh` on the host (the daily cron job, run once by hand ahead of its 19:00 UTC slot) with
image `9b099ae`: `ambil`, `kira` and `bina` in a one-off container, then the new site swapped in. Snapshot
`2026-11-23T13:48:23Z`. Checks with `curl` from the build host.

| Measure | Value |
|---|---|
| Refresh, start to public page 200 | 14 min 24 s wall (13:48:23 → 14:02:47 UTC); fetch is most of it, one call at a time |
| Credits (`/v1/key/info` used today, before → after) | 398 → 793: 395 credits, the same as the K1 fetch |
| `map` | active 7,890 · inactive 1,750 · untracked 29,710 = 39,350 ids; `info` 39,350 requested, 39,350 received |
| `date_added` (birth date, ADR 0004) | 9,640 of 9,640 active + inactive assets; 0 without (`no_birth` 0 in the built model) |
| Inactive share, all tracked assets | 1,750 of 9,640 = 18.2 % (95 % Wilson interval 17.4–18.9 %) |
| Groups with a share (n ≥ 100) | quarter 32 of 56, tag 9 of 12, chain 9 of 10 |
| Findings (rule of ADR 0016) | 2: native coins 1,458 / 2,145 (68.0 %, 66.0–69.9) against Solana 1 / 1,488 (0.1 %, 0.0–0.4); no tag 1,718 / 2,555 (67.2 %, 65.4–69.0) against `solana-ecosystem` 0 / 1,223 (0.0 %, 0.0–0.3) |
| Site built | 19,456 pages, 302 MB |
| Sample notice on `/` after the swap | 0, three checks 10 s apart; headline 9,640 and 18.2 % |
| 9 main pages (`/`, `/ms/`, `/cari/`, `/kaedah/`, `/resit/`, `/maklum-balas/`, `/dapatan/`, `/kohort/`, `/nasib/`) | HTTP 200 on all 9; `/` `Cache-Control: no-cache, no-transform` |
| Proof button, `/api/bukti/1` | HTTP 200, `"source": "live"`, CoinMarketCap HTTP 200, `credit_count` 1 |
| Time to first byte on `/`, 20 requests | p50 188 ms, p95 413 ms, max 807 ms (target p95 < 500 ms) |
| Fate table (`listings/historical`) | built after F1c, see below |
| Browser checks on the live site (`e2e/shots.py https://aktuari.sasateguh.com --require-live-proof --symbol PEPE`) | 107 checks, 0 failed: Chromium 1440 light and dark, WebKit iPhone 13, WebKit 320 px, English and Malay; no overflow, no clipped chart text, 0 console errors |
| Unit suite after the README update | 230 tests, OK, 74 s on the build host |

## F1c: fate table within the Basic plan's window (2026-11-23, 15:05–15:08 UTC)

Command: `aktuari ambil --history-only`, then `kira` and `bina`, in the deployed image `d246243` on the live store
(ADR 0017). Snapshot of today's catalogue: 2026-11-23T13:48:23Z.

| Measure | Result |
|---|---|
| `listings/historical` calls | 12 (2025-12-01 to 2026-11-01, first of each month), 12 HTTP 200, 0 refused |
| Credits | 12 (`/v1/key/info` credits used today 798 before, 810 after) |
| Top 100 of each date now active / inactive / untracked or not listed | 100 / 0 / 0 on all 12 dates |
| Still in today's top 100 | 83 (2025-12-01), 84, 88, 89, 90, 88, 90, 90, 92, 93, 94, 95 (2026-11-01) |
| Rows linked to their receipt on `/nasib/` | 12 of 12 (`/resit/#r-<sha12>`; the 2025-12-01 anchor checked live) |
| Fate finding | none: PRD §5 keeps a one-year fate table out of the findings |
| Browser checks on the live site (`e2e/shots.py … --require-live-proof --symbol PEPE`) | 107 checks, 0 failed (Chromium 1440 light/dark, WebKit iPhone 13, WebKit 320 px, EN and MS) |

## G0: first measurement with an API key (2026-11-23, 08:24–08:25 UTC)

Command: `python tools/measure_p0.py --receipts docs/receipts/p0-2026-11-23.json` with `CMC_API_KEY` set. Receipts
(15, no key in them): `docs/receipts/p0-2026-11-23.json`.

| Measure | Value |
|---|---|
| Plan (`/v1/key/info`) | 15,000 credits a month, 50 calls a minute (Basic) |
| Calls / credits used | 15 calls, 3 credits (14,997 left this month) |
| `map` active | 7,890 assets; 7,889 with `first_historical_data` and `last_historical_data` |
| `map` inactive | 1,750 assets; 0 with either date field (keys absent) |
| `map` untracked | 29,709 assets; 1 with either date field |
| `map` credit cost | 0 per page of up to 5,000 (9 pages) |
| `info` sample, 100 ids per status (1 credit each) | tags: active 98, inactive 47, untracked 44; `date_added` 300 of 300; `date_launched` 60 / 3 / 68 |
| `listings/historical?date=2014-01-01` | HTTP 400, `error_code` 400: plan allows 12 months of history |

Consequence (ADR 0004): no date for when an asset became inactive, so no lifetime curve; the headline becomes the
inactive share by cohort. The fate table is limited to the last 12 months while the key is Basic.

## K1: first full keyed fetch and the inactive share (2026-11-23, 09:30–09:44 UTC)

Commands, with `CMC_API_KEY` set: `python -m aktuari ambil`, `python tools/freeze_groups.py`, `python -m aktuari kira`.
Snapshot `2026-11-23T09:30:20Z`; 406 calls, 404 receipts read by `kira`.

| Measure | Value |
|---|---|
| Credits (`/v1/key/info` used today, before → after) | 3 → 398: 395 credits for the full fetch (`map` 0, `info` 394, `listings/latest` 1) |
| `map` (H1 coverage) | active 7,889 · inactive 1,750 · untracked 29,709 = 39,348 ids |
| `info` | 39,348 requested, 39,348 received, 0 refused |
| `date_added` (share birth, ADR 0004) | 9,639 of 9,639 active + inactive assets; 0 without |
| Inactive share, all tracked assets | 1,750 of 9,639 = 18.2 % (95 % Wilson interval 17.4–18.9 %) |
| Birth-quarter groups | 56 quarters; 32 with n ≥ 100 get a share |
| Tag groups (12 frozen + no tag) | 12 present, 9 with n ≥ 100; no tag: 1,718 of 2,554 inactive (67.3 %) |
| Chain groups (8 frozen + native + other) | 10, 9 with n ≥ 100; native coins: 1,458 of 2,144 inactive (68.0 %) |
| Lifetime curve | 7,889 active assets, 0 events: no inactive asset has an end date (ADR 0004) |
| `kira` time | 12 s on the build host |

Groups frozen in `config/aktuari.json` by `tools/freeze_groups.py` from this snapshot (untracked assets do not rank).
Most inactive assets carry no tag today and are native coins; that is what the catalogue holds, not a finding yet.

## F1a: findings on the inactive share (2026-11-23, real snapshot 2026-11-23T09:30:20Z)

Rule (ADR 0016): n ≥ 500 in each group, Wilson 95% intervals apart, gap ≥ 10 points, each group in at most 1 finding,
at most 5. Target 3–5 findings; **2 pass** on this snapshot (below target; no threshold changed):

| Finding | Group A: inactive / n (share, 95% CI) | Group B: inactive / n (share, 95% CI) | Gap | χ² (1 df) |
| --- | --- | --- | --- | --- |
| `chain-native-vs-solana` | 1,458 / 2,144 (68.0%, 66.0–69.9) | 1 / 1,489 (0.1%, 0.0–0.4) | 67.94 | 1,687.63, p < 0.0001 |
| `tag-no-tag-vs-solana-ecosystem` | 1,718 / 2,554 (67.3%, 65.4–69.1) | 0 / 1,224 (0.0%, 0.0–0.3) | 67.27 | 1,510.01, p < 0.0001 |

Why not more: no quarter has both 500 assets and a gap ≥ 10 points to another quarter of 500 (old quarters with high
shares hold fewer than 500 assets each); Ethereum (9.9%) against BNB (0.8%) or Solana (0.1%) is under 10 points; every
other passing pair repeats native coins or untagged assets. The p value underflows to 0 in double precision and is shown
as "< 0.0001". Native coins and untagged assets overlap heavily, so the two findings are not independent.

Checks: real build 19,454 pages in 57 s; `e2e/shots.py --symbol PEPE` 104 checks (Chromium 1440, WebKit iPhone 13,
WebKit 320, English and Malay, both finding pages included) 0 failed; unit suite 230 tests OK; sabotage: dropping the
per-group limit turns `test_no_group_is_used_more_than_the_limit` red.

## K1c: asset pages and receipts at real scale (2026-11-23, real snapshot 2026-11-23T09:30:20Z)

Commands: `python -m aktuari bina --out <folder>` from the real model and catalogue, then a focused browser check of
`/resit/`, `/ms/resit/`, `/resit/#r-<an info receipt>`, a `PEPE` search and the first linked result, on WebKit iPhone 13,
Chromium 320 px and Chromium 1440 px (ADR 0015).

| Measure | Value |
|---|---|
| Pages built (asset pages for active and inactive only) | 19,450 (was 78,868) |
| Build time / size | 80 s wall, 16 s CPU; 302 MB (was 6 to 16 min, 1.1 GB) |
| Receipts page height (404 calls, 3 endpoints) | 2,579 px desktop, 5,250 px iPhone 13, 6,126 px at 320 px (was 109,140 and 387,132 px) |
| Link to one `info` receipt | its folded list opens and the row is at the top of the screen, in all three browsers |
| Search `PEPE` | 254 matches, first 40 shown, 16 with a page link; the first link opens a PEPE asset page, all three browsers |
| Horizontal overflow / console errors | none / 0 on every checked page |
| `make check` on Depot CI, clean checkout | 231 tests, OK, 9 s; gate OK (127 s on the build host at load average 30, over the 60 s H3 limit) |
| Deploy `8664f10` (2026-11-23 12:56 UTC) | public checks 1 to 3: `/resit/` has the endpoint summary, `/cari/` lists `paged` active and inactive; still the sample build until the 19:00 UTC refresh |

## K1b: the site shows the inactive share (2026-11-23, real snapshot 2026-11-23T09:30:20Z)

Commands: `python -m aktuari kira`, `python -m aktuari bina --out <folder>`, then
`python e2e/shots.py <folder> <shots> --symbol PEPE` (Chromium 1440 light and dark, WebKit iPhone 13, WebKit 320 px;
every fixed page, one group with a share, one too small for one, a finding, a PEPE search and three asset pages, in
English and Malay).

| Measure | Value |
|---|---|
| Pages built from the real model and catalogue | 78,868 (39,348 assets and every other page, two languages) |
| Build time / size | 6 min 28 s and 16 min 28 s wall (59 s and 65 s CPU; the rest is writing files on a busy host, load average about 26); 1.1 GB |
| Browser checks | 98 checks, 0 failed: no horizontal overflow, no clipped chart text or caption, 0 console errors |
| Receipts page height (404 calls) | 109,140 px on desktop, 387,132 px on a 320 px phone; shots of pages over 8,000 px are cut at 8,000 px |
| `data/shares.csv` | 1 row for all assets + 78 group rows; groups under 100 assets have empty share cells |
| Deploy `14dc629` (2026-11-23 12:00 UTC) | public check 1: 12 paths 200, `/` `cache-control: no-cache, no-transform`; serves the sample build until the daily refresh builds from real data |

The receipts page grows with every call; at this size it is a long scroll on a phone. Found here, not changed in K1b.

## Keyless API (2026-11-22, fixtures for offline tests)

Command: `python tools/keyless_fixtures.py`, then `--only map_inactive,info_pepe,listings_latest --interval 90`, then
`--only map_inactive`. No API key. Receipts: `tests/fixtures/keyless/receipts.json`.

| Measure | Value |
|---|---|
| Calls sent | 9 (15:58:27–16:05:29 UTC) |
| HTTP 200 | 5, `credit_count` 1 each |
| HTTP 429, `error_code` 1022 ("limit for anonymous access") | 4 |
| First run, 30 s spacing | calls 2, 4 and 5 of 5 refused |
| `map` `active` with `aux` date fields | 20 of 20 assets have `first_historical_data` and `last_historical_data` |
| `map` `inactive` with the same `aux` | 0 of 20 have either date field |
| `map` `untracked` with the same `aux` | 0 of 20 have either date field |
| `info?symbol=PEPE` | 33 distinct assets |
| `status.error_code` type | integer on 4 endpoints; string `"0"` on `/v3/cryptocurrency/listings/latest` |

## API feedback page (F2, 2026-11-22, fixture build)

Command: `python -m unittest tests.test_feedback`, then a Playwright check of `/maklum-balas/` and `/ms/maklum-balas/`
on Chromium 1440, WebKit iPhone 13 and WebKit 320 px.

| Check | Result |
|---|---|
| Issues under "Where it got in the way" | 5, each with a `curl` command |
| Receipt hashes cited in `FEEDBACK.md` | 9 (every keyless receipt), all found in `tests/fixtures/keyless/receipts.json` |
| Sabotage: one cited hash changed / one `curl` removed | test fails both times |
| Horizontal overflow, 6 page loads | 0 (`scrollWidth` = `clientWidth`; code blocks scroll inside their box) |
| Console errors | 0 |

## Search and asset pages (W3, 2026-11-22, fixture build)

Same command and four runs as W1. 101 checks: the W2 pages plus `/cari/`, `/cari/?q=SAMPLE` and three asset pages
(one sharing the repeated symbol, one active with similar assets, one untracked), in both languages, and in each
language on Chromium 1440, WebKit iPhone 13 and WebKit 320 px: type `SAMPLE` on `/cari/`, expect several results,
follow the first to its asset page.

| Check | Result |
|---|---|
| Horizontal overflow (`scrollWidth > clientWidth`) | 0 of 101 |
| Clipped text | 0 of 101 |
| Console errors | 0 of 101 |
| Search `SAMPLE` → results → asset page | 6 of 6 (12 results each time) |

Fixture build: 10,146 HTML pages (10,000 asset pages), 148 MB on disk, 27 s. Search index: 37 shards, largest
10,865 bytes. `make check`: 122 tests OK and the site build, 22.6 s wall time.

## Server and live proof (W4, 2026-11-22, fake CoinMarketCap on 127.0.0.1)

Command: `python -m unittest tests.test_proof tests.test_server` (25 tests, OK), and `aktuari layan` started against
the fake API with a placeholder key, then `GET /api/bukti/1` twice and `GET /`.

| Check | Result |
|---|---|
| First `/api/bukti/1` | HTTP 200, `"source": "live"`, receipt `credit_count` 1, excerpt of 5 fields |
| Second `/api/bukti/1` | HTTP 200, `"source": "cached"`, `"reason": "fresh_cache"`, no new call |
| `Cache-Control` | HTML `no-cache, no-transform`; API `no-store, no-transform` |
| Key in any answer, receipt or stored body | 0 (sabotage: putting the key in the `curl` line turns the test red) |
| Forged `CF-Connecting-IP` from a non-Cloudflare hop | ignored (sabotage: trusting it turns 5 tests red) |
| Limits in tests | 3rd call from one visitor in a minute: 429 or last answer; 7th call overall: 429 |

## Offline demo (J0, 2026-11-22, Docker on the build host)

Command: `bash demo/run.sh --check` in a clean copy from `git archive HEAD` (commit `96968c6`), no `CMC_API_KEY`.

| Check | Result |
|---|---|
| `/` and `/ms/` | HTTP 200, 200 (site built in the container from the sample fixture: 10,146 pages) |
| `/api/bukti/24478` | HTTP 200, `"source": "cached"`, `"reason": "recorded"` |
| `/api/bukti/1` (not recorded) | HTTP 503, `"reason": "no_key"`; `--check` exits 1 |
| Start to check passed | 12.3 s wall time (image already pulled) |
| Containers left after `--check`, a failed check, Ctrl-C | 0, 0, 0; dangling volumes 8 before and 8 after |
| Edited recording | refused (`tests.test_recorded`: changing one name in the fixture stops loading) |

## Deploy (D1, 2026-11-22, https://aktuari.sasateguh.com, sample build — no API key on the host yet)

Command: `bash deploy/deploy.sh` (image `9bc3b32`, then `f936e8c`); checks with `curl` from the build host.

| Check | Result |
|---|---|
| H4 pages `/`, `/ms/`, `/cari/`, `/nasib/`, `/kaedah/`, `/resit/`, `/maklum-balas/` | HTTP 200 on all 7, first public check after each deploy |
| H4 pages without the trailing slash (`/cari`, `/nasib`, `/kaedah`, `/resit`, `/maklum-balas`, `/ms/cari`) | 301 to the slashed URL before `a913829`; HTTP 200 on all 6 after deploying `a913829`, three checks 10 s apart |
| HTML `Cache-Control` | `no-cache, no-transform` |
| `Content-Encoding` with `Accept-Encoding: gzip` | `gzip` on `/` and on `/static/base.css` |
| `http://` | 301 to `https://` |
| Time to first byte on `/`, 20 requests | p50 131 ms, p95 277 ms, max 288 ms (target p95 < 500 ms) |
| `/api/bukti/24478` | HTTP 200, recorded keyless answer labelled cached (no key on the host) |
| `deploy.sh --rollback` | previous image `9bc3b32` running again, 7/7 pages 200 |
| Refresh under cron's environment (`env -i HOME PATH=/usr/bin:/bin`) | no key: "skipped", exit 0, no container run |
| Refresh chain in the image with a placeholder key | `aktuari ambil: not built yet`, exit 2 (skipped quietly until K1) |
| Uptime check under cron's environment | exit 0, state `0 0`, nothing on stderr |
| Cron entries | refresh `0 19 * * *` UTC (03:00 Asia/Kuala_Lumpur), uptime every 5 minutes |

## Browser checks on the live site (D2/G2, 2026-11-22, https://aktuari.sasateguh.com, sample build — no API key yet)

Command: `python e2e/shots.py https://aktuari.sasateguh.com <folder>` (Playwright; Chromium 1440×900 light and dark,
WebKit iPhone 13, WebKit 320 px). Pages are found from the live site itself (`e2e/sources.py`): the 8 fixed pages, one
drawn and one undrawn group, the first finding, a search with results and three asset pages, in English and Malay.
The same command on the local fixture build: 104 checks, 0 failed (no proof button there).

| Check | Result |
|---|---|
| Checks run | 107: 95 page loads + 12 journeys; 0 failed; about 4–5 minutes on the shared build host |
| Horizontal overflow (`scrollWidth > clientWidth`) | 0 of 95 (largest `scrollWidth − clientWidth` = 0) |
| Console errors | 0 apart from the expected failed-resource line for the refused proof call |
| Chart reading line answers pointer or tap | 13 of 13 pages with a readable curve |
| Search for a shared symbol, both languages | 12 results, first result opens its asset page, 6 of 6 runs |
| Language choice remembered | choose Malay on `/`, open `/kaedah/` → `/ms/kaedah/` with `lang="ms"`; choose English, open `/ms/` → `/`; 3 of 3 engines |
| "Show the live CoinMarketCap call" on `/aset/29/` | HTTP 503 `no_key` (no key on the server yet); the page says "not available right now (HTTP 503)", no overflow after the answer; 3 of 3 engines |

Not yet measured: the button with a real CoinMarketCap answer. After the key is on the server, rerun with
`--require-live-proof` (the proof must be HTTP 200 with a live or cached answer).

The first live run reported the refused proof call's console line against the search row: the journeys ran first and
their console lines were sorted afterwards. Each journey's lines are now read as soon as it ends.

## Unit tests (offline gate)

On GitHub Actions: the `ci` workflow (`.github/workflows/ci.yml`, `scripts/gerbang-ujian.sh`) was switched back on on
2026-12-06 after the same script passed from a clean checkout of `bac7343` on a separate CI machine; the run for each
push to `main` is listed under the repository's Actions tab.

Command: `make check` on the host, 2026-11-22 (after J0): 155 tests, OK, and the site built from the fixture model
and catalogue (10,146 pages); 45.1 s wall time for the whole check on a shared, busy host (limit 60 s, H3; 24.3 s after
W4 on a quieter host). After `a913829`: 168 tests, OK, but 171 s wall time with a load average of 25 on 16 cores
(the H3 60 s limit was missed on that run; the same suite took 45.1 s earlier the same day). After the README work (J1, no code change): 172 tests, OK, 10,146 pages, 26.1 s.

## H2: Kaplan–Meier, Greenwood log-log bands and log-rank against lifelines (2026-11-22)

Command: `uv run --frozen python -m unittest tests.test_stats_km -v` (the maximum differences print at the end).
Reference: `tests/fixtures/km_reference.json`, made by `tools/make_km_reference.py` with lifelines 0.30.3, numpy 2.5.5,
pandas 2.3.3. Four data sets: 300, 500, 25 and 27 subjects; 298 timeline points in total. Target: at most 1e-6.

| Quantity compared | Max absolute difference |
|---|---|
| S(t) at every timeline point and at 12/24/36 | 1.3e-15 |
| Lower band (log-log, 95 %) | 3.8e-15 |
| Upper band | 1.3e-15 |
| Median and its interval (time) | 0 |
| Log-rank statistic (df 1 and df 3) | 2.1e-14 |
| Log-rank p value | 3.5e-18 |

Sabotage: replacing the log-log band with the plain linear Greenwood band turns the H2 test red (first difference
0.0136 on the lower band); restoring it turns it green.


## Site layout checks (W1, 2026-11-22, fixture build)

Command: `python e2e/shots.py _site <folder>` after `make site` (Playwright; Chromium 1440×900 light and dark, WebKit
iPhone 13, WebKit 320 px). 21 page loads: `/`, `/kaedah/`, `/resit/` in both languages (dark: English only).

| Check | Result |
|---|---|
| Horizontal overflow (`scrollWidth > clientWidth`) | 0 of 21 |
| Console errors | 0 of 21 |
| Chart reading line answers pointer (desktop) and tap (WebKit phone) | 7 of 7 home pages |

The numbers on these pages are synthetic (ADR 0006); the layout is what is measured here.

## Site layout checks (W2, 2026-11-22, fixture build)

Same command and four runs as W1. 65 page loads: `/`, `/kohort/`, `/nasib/`, `/dapatan/`, `/kaedah/`, `/resit/`,
`/maklum-balas/`, one drawn group, one group below the minimum size and the first finding, in both languages (dark:
five English pages).

| Check | Result |
|---|---|
| Horizontal overflow (`scrollWidth > clientWidth`) | 0 of 65 |
| Console errors | 0 of 65 |
| Chart reading line answers pointer (desktop) and tap (WebKit phone) | 13 of 13 pages with a readable curve |

Clipped text was not checked in W2: on WebKit phones the fate chart cut its `100%` tick, the fate and cohort table
notes were cut by their scrolling box and the fate table broke snapshot dates over two lines. See W2b.

## Site layout checks (W2b, 2026-11-22, fixture build)

Same command, runs and 65 page loads as W2. New check: no clipped text (SVG labels inside their `<svg>`, table notes
and captions inside the nearest box that hides or scrolls overflow, fate snapshot dates on one line).

| Check | Before the fix (W2 code) | After |
|---|---|---|
| Pages with clipped text | 7 of 65 (`/nasib/`, `/kohort/` on WebKit iPhone 13 and 320 px, both languages) | 0 of 65 |
| Horizontal overflow (`scrollWidth > clientWidth`) | 0 of 65 | 0 of 65 |
| Console errors | 0 of 65 | 0 of 65 |

Fixture build size: 144 HTML pages, 4.4 MB in total; the home page went from 393 KB to 96 KB once chart points were
thinned to one per plot column (ADR 0007).

