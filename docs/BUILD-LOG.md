# Build log

One line per day.

- 2026-11-22 — Repository skeleton: Python 3.12 stdlib package, config reader and checks, locale parity, CLI with five
  commands, secret scan with a sabotage test, offline gate for GitHub Actions and Depot CI (ADR 0001); CoinMarketCap
  client with pacing, retries and one receipt per call, SQLite + gzip raw store, keyless fixtures (ADR 0002); Kaplan–Meier
  with Greenwood log-log bands and log-rank on the standard library, checked against lifelines to 4e-15 (ADR 0003).
- 2026-11-22 — Static site (ADR 0006): model of derived statistics, synthetic offline fixture, `/`, `/kaedah/`,
  `/resit/` in English and Malay, build-time SVG Kaplan–Meier chart with a 95% band and life table, every number linked
  to its source; `make check` builds the site. Groups by birth quarter, primary tag and chain with a minimum size, the
  findings rule, the top-100 fate table and CSV of derived statistics (ADR 0007): `/kohort/`, `/kohort/<key>/`,
  `/nasib/`, `/dapatan/`, `/dapatan/<id>/`, `/maklum-balas/`.
  Layout fix after review: the fate bar chart keeps its `100%` tick inside the plot, table notes on `/nasib/` and
  `/kohort/` sit below the scrolling box, snapshot dates stay on one line; `e2e/shots.py` now fails on clipped text.
  Asset search and asset pages (ADR 0008): a separate asset catalogue, a search index split by first character,
  `/cari/` and `/aset/<id>/` with group odds at 12 and 24 months, the 10 most similar assets and the live-call button.
  `aktuari layan` (ADR 0009): one standard-library server for the site and `/api/bukti/<id>`, with a per-id cache,
  per-visitor and global limits, a monthly credit floor, the last answer labelled "cached" when a call is refused,
  and the visitor address read from `CF-Connecting-IP` only through a Cloudflare hop.
  Offline demo (ADR 0010): `demo/run.sh` serves the sample site from the stock Python image with Docker only, and
  `aktuari layan --recorded` answers `/api/bukti/<id>` for the 33 ids in a recorded keyless response, labelled cached.
  Deploy (ADR 0011): one container behind Traefik with `compress`, `deploy/deploy.sh --rollback`, a daily refresh
  and an uptime check from host cron.
  2026-11-22 (later): folder pages answer without the trailing slash (no 301); deploy checks cover both forms.
  Browser checks run against the live URL too (pages found from the site, remembered language, proof button).
  README for judges (endpoints, API evidence, measured results, limits), Malay summary, community files.
  FEEDBACK.md from the keyless receipts (what the API made possible, where it got in the way, a curl for each issue),
  shown on `/maklum-balas/`; a test checks that every receipt it cites exists.
- 2026-11-23 — Fetch and compute (ADR 0012): `aktuari ambil` (map pages, info batches that skip or split on a 400,
  listings, key info before and after; Basic mode within the daily credit budget; dry run with estimated credits) and
  `aktuari kira` (latest snapshot in the store -> model + catalogue), tested against a stand-in API; no key yet.
  `kira` on the keyless shape (inactive rows without dates, 3,600 assets) skips the undefined log-rank tests with a
  reason instead of crashing, and refuses a map run that stopped half way. First keyed measurement (G0, `tools/measure_p0.py`): Basic plan, 7,890 active / 1,750 inactive /
  29,709 untracked; no dates for inactive assets, history limited to 12 months. ADR 0004: inactive share by cohort
  instead of lifetime curves; FEEDBACK.md updated with keyed receipts.
  First full keyed fetch (395 credits, 39,348 ids, `info` for all); tag and chain groups frozen from it
  (`tools/freeze_groups.py`; untracked assets do not rank); model schema 3 adds the inactive share by quarter, tag and
  chain with Wilson intervals (ADR 0013): 18.2 % of 9,639 tracked assets inactive.
  Site switched from lifetime curves to the inactive share (ADR 0014): home, group and asset pages, quarter timeline
  and tag/chain charts, `shares.csv`; the catalogue dates assets by `date_added`. First build from real data: 78,868 pages.
  Asset pages only for active and inactive assets, untracked found by search only; receipts summed by endpoint with
  folded call lists (ADR 0015): real build 19,450 pages, 302 MB, 80 s.
  Findings redefined for the inactive share (ADR 0016): two-proportion test, no group repeated; 2 findings on real data.
  First real build live (refresh run once ahead of its cron slot): 9,640 assets, 18.2% inactive, 2 findings; README
  and screenshots now describe the real site and its limits.
  Fate table from `listings/historical` within the Basic plan's 12 months (ADR 0017): 12 monthly top 100s,
  12 credits; all still active, 83–95 still in the top 100.
  Independent recount from the raw responses (`tools/recompute.py`): 429 numbers, 0 differences; every number on a
  finding page links to its receipts, measured by `tools/receipt_links.py` (124 linked, 0 unlinked).
  Demo video: 99 s from captures of the live site, with narration and captions; −16.5 LUFS, every number
  on screen listed with its source in TEST-RESULTS.
  Link previews and a favicon on every page (preview image = a screenshot of the live site);
  H1–H7 summary in TEST-RESULTS with a simulated Basic-mode day (12 calls, 10 credits). Error replies are no longer
  cached (a 404 for the favicon had stayed at the CDN after the file was deployed).
- 2026-11-27 — The key answers as the Startup plan since 24 November, so the plan window is lifted (ADR 0018): 24 older
  `listings/historical` dates fetched (24 credits), fate table from 2014-01-01. Fate finding: of the top 100 of
  2014-07-01, 47 are inactive on CoinMarketCap today and 6 still in the top 100; listed after the share findings,
  shaded on `/nasib/`, recounted by `tools/recompute.py` (437 numbers, 0 differences).
- 2026-12-05 — Three-status census in the model (ADR 0025, schema 6): counts active, inactive and untracked and the
  share active of all listed assets, overall and per year added; untracked stays its own status. On the 4 December
  snapshot: 7,760 of 39,418 active (19.7 %); recounted by `tools/recompute.py` (535 numbers, 0 differences).
  The home page now opens with that census (a field of 100 squares in status order and stacked bars by year added);
  the 18.4 % inactive share follows, scoped to assets that are active or inactive. `/kohort/` gains the census table
  with an untracked column, the era counts (1,620 of 1,751 inactive added before 2019; 28,475 of 29,907 untracked
  added 2019 or later) and the 2020-01-01 top 100 (0 inactive, 25 untracked or no longer listed).
  Asset pages count the untracked assets of the quarter (in the quarter row of the group table) and of the similar
  group (under the similar list); the method page and both finding pages state the era split; `FEEDBACK.md` reports
  that inactive or untracked depends on when an asset was added.
  The home page headline is now that count ("7,760 of the 39,418 assets CoinMarketCap lists are active today", ADR
  0026), the 60-second check ends on the live call, and the receipts page lists the newest 25 calls per endpoint with
  every call in `/data/receipts.csv` (7.2 MB of HTML down to 75 KB).
  For the Basic plan after close: a dry run on the 5 December snapshot (12 calls, 10 credits), December credits
  counted from the receipts (ceiling 10,175 of 15,000), the live-call floor raised to 7,000 credits, cached live
  answers read back from the receipt store after a restart and named on the asset page, and the uptime monitor kept to
  30 December (ADR 0027).
  Demo video v2 (99 s): opens on the three-status census, the chart by year added, the 10 July 2019 change and the
  top 100 of 1 July 2014, then the live call and the receipts; numbers in TEST-RESULTS "Demo video".
  README and Malay summary rewritten around the census with the 5 December numbers, the required-items table and the
  10 July 2019 limit (TEST-RESULTS "README numbers at release 2").
- 2026-12-06 — Monthly rankings since 2013 at full depth (ADR 0028): `ambil --rankings` read `listings/historical`
  on the first day of all 164 months from May 2013, 5,000 rows a call and further pages by `start`, into a store of
  its own. A short page no longer ends a date unless its highest rank is below the page's last rank: a second run
  fetched 5 pages the first had skipped; 243 calls, 736,800 rows, 7,446 credits from the receipts (TEST-RESULTS
  "Monthly rankings since 2013").
- 2026-12-06 — Findings within one year added and shared symbols (ADR 0029): the site leads with groups compared
  inside one year on the share active out of every listed asset (5 pass; 2022 Ethereum 14.2% against no token
  platform 4.0%), the inactive-share findings move under the label heading, a symbols page counts 18,364 of 39,419
  assets sharing a symbol, and 333 "(Derivatives)" listings get their own chain group. Recount: 0 differences.
- 2026-12-06 — Screenshots retaken from the live site after the chain group rename: the home page browser frame
  (`e2e/frames.py`) and the README desktop and phone images now show "No token platform" and the current headline.
- 2026-12-06 — Life table from the monthly rankings (ADR 0031): of every 1,000 assets that entered CoinMarketCap's
  monthly ranking, 398 were still ranked two years later (median 18 months); new page `/jadual-hayat/`, a ranking line
  on every asset page, chains compared within an entry year (2021 and 2022: Ethereum tokens stay ranked longer than
  BNB tokens), and ever-ranked counts by status. Behind `life_table.enabled`; recount 0 differences.
- 2026-12-06 — Demo video v3 (100 s): the life table, the ranking history of untracked assets, a BitConnect search with
  its first and last ranked month and the live call; the line about assets added this year removed. Numbers from the
  2026-12-06T19:00:53Z snapshot, measured in `docs/TEST-RESULTS.md`.
- 2026-12-06 — Release notes for 1.1.0: README, README.ms and FEEDBACK.md quote the 2026-12-06T19:00:53Z snapshot and the
  life table; the monthly rankings fetch is listed as an endpoint use; page descriptions lead with the census; the home
  page device frames are retaken from the live site.
  The README links the uploaded demo video (the 99 s cut of 5 December) and the post on X; tag `v1.1.0`.
- 2026-12-06 — The `ci` workflow on GitHub Actions is switched back on and can be started by hand; release 1.1.1.
- 2026-12-07 — The live call reply on asset pages keeps to the reading column and wraps long lines; the browser checks
  measure it on the static and the client asset page. Release 1.1.2.
- 2026-12-07 — The receipts page lists the life table's ranking calls (`#rankings`, counted from the receipts) with a
  CSV, and the life-table numbers link there. Release 1.1.3.
- 2026-12-07 — README: the 60-second check for judges moves above the measured results, a one-line life-table
  measurement sits under the title, and the section on build tools and its separate file are removed. Release 1.1.4.
- 2026-12-07 — Live-call floor measured for the judging weeks (ADR 0032, supersedes 0027): December had used 9,856
  credits, so the floor drops from 7,000 to 1,000 and the Basic refresh budget from 300 to 25 a day; the live call
  keeps about 2,800 credits after close. Release 1.1.5.
- 2026-12-07 — Plain words on the first screen (ADR 0033): the search moves under the headline with a question as
  its label (inside 1440×900 and the iPhone 13 screen in both languages), two life-table findings in sentences over
  the chart, the two compared years marked in the chart, jargon replaced on home and asset pages, a glossary on the
  method page. Release 1.1.6.
- 2026-12-07 — Rank history on asset pages (ADR 0034): monthly `cmc_rank` read from the 243 stored ranking pages into
  the life-table document, a log-scale rank chart on static and client asset pages, highest and latest rank, and the
  chance an asset ranked as long leaves within 12 months (Kaplan–Meier with a Greenwood interval). Release 1.1.8.
  Release 1.1.9: one rank chart per page instead of two, whole units and relative steps; the site is +15% on disk
  (+18.4% in file content) over its size before the chart, within the 20% limit. Release 1.1.10: a walk-forward test of the life table on its page (ADR 0035): the rate from earlier years missed its 95% band in 9 of 9 entry years. Release 1.1.11: demo video v4 (80 s) measured and its numbers listed against the live site. Release 1.1.15: census counts link to the map calls they come from; the receipts data section lists each endpoint behind the numbers.
- 2026-12-08 — Release 1.1.21 (ADR 0036): `/aset/<id>/` without a static page redirects to `/aset/?id=<id>`; any
  other missing address gets a designed 404 page (EN + MS, snapshot date, search box, `noindex`). Release 1.1.22: one-click examples under the home search. Release 1.1.23: asset pages count calendar months since the first ranking (FTX Token 88, not 89). Release 1.1.24 (ADR 0037): findings leave out the "No listed tag" group; the findings page leads with the life-table and fate findings and shows tag coverage by status. Release 1.1.25 (ADR 0038): share of assets leaving the ranking within 12 months by rank band and months ranked, from the stored rankings, with a walk-forward test (20 of 148 rates inside the band); no page change yet. Release 1.1.26 (ADR 0039): that table on the life table page (`#rank-bands`) and one sentence on each asset page ranked now, from the cell of its rank today and its age. Release 1.1.27: the rank labels of that table break only at the dash on phones (WebKit, iPhone 13 and 320 px). Release 1.1.30: search orders by exact match, active status and the latest monthly rank (Pepe, Solana, OFFICIAL TRUMP and Terra first), and each result shows its rank and month or its id. Release 1.1.42 (ADR 0045): the rank-band exit rate split by price drawdown from the stored monthly bodies, on `/jadual-hayat/#drawdown` and the asset card.
- 2026-12-09 — Release 1.1.52 (ADR 0049): Bitcoin, Litecoin and the other assets ranked since the first monthly ranking (6 of 7 still ranked) get a rate on their card, in search and on `/semak/`, read at their least age (163 months, the last age band); the rank-band table is unchanged. Release 1.1.53: one demo video (v5, 85 s) on every surface, new README opening and page meta description, Dependabot pull requests off while judged.
- 2026-12-09 — Release 1.1.54 (ADR 0050): `/semak/` rate bars are the rate on a 0-100 % track, not a share of the list's highest rate; live e2e 10/10 with TRUMP's bar at 9.6 % of the track; 531 tests. Release 1.1.55 (ADR 0051): where the assets of each rank band were 12 months later (left, lower band, same band, higher band) on `/jadual-hayat/#rank-outcomes` and in every asset card; recounted from the 243 raw pages with 0 differences; 542 tests. Release 1.1.56 (ADR 0052): the 125 coins behind the 4.8 % (new top-100 entrants that left the ranking within 12 months) listed on `/jadual-hayat/#top100-exits` with links to their pages; 550 tests. Release 1.1.58 (ADR 0053): the home page check is the "For judges" section (`#for-judges`) with links to the slide deck, how it is built and how to run the tests; 553 tests.
