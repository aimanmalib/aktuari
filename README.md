<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Aktuari"></p>

<h1 align="center">Aktuari</h1>

<p align="center"><a href="https://github.com/aimanmalib/aktuari/actions/workflows/ci.yml"><img src="https://github.com/aimanmalib/aktuari/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="https://github.com/aimanmalib/aktuari/blob/main/LICENSE"><img src="https://img.shields.io/github/license/aimanmalib/aktuari" alt="Licence: MIT"></a></p>

<p align="center"><b>Mortality tables for every coin CoinMarketCap has ever tracked.</b> · <i>Jadual mortaliti untuk setiap syiling yang pernah dijejak CoinMarketCap.</i><br>
<a href="https://aktuari.sasateguh.com"><b>live site</b></a> · <a href="https://youtu.be/jm8VGsyH4g4"><b>▶ demo video, 80 s</b></a> · <a href="docs/deck.pdf"><b>deck (PDF, 10 slides)</b></a> · <a href="#for-judges-check-it-in-60-seconds">60-second check</a> · <a href="#run-it">run it</a> · <a href="#coinmarketcap-endpoints-used">endpoints</a> · <a href="#evidence-of-real-api-calls">API evidence</a> · <a href="#limits">limits</a> · <a href="README.ms.md">Bahasa Melayu</a><br>
Built in Malaysia by <a href="https://aimanmalib.com">Aiman Malib</a> · <a href="https://sasateguh.com">Sasa Teguh</a></p>

Of every 1,000 assets that entered CoinMarketCap's monthly ranking since 2013, 398 were still ranked two years
later; for the 2023 entrants it was 256.

<p align="center"><img src="docs/images/screenshot-desktop.png" width="640" alt="Aktuari home page on desktop: the life-table headline, a search box with one-click examples, and the FTX Token asset page in a browser and a phone frame"> <img src="docs/images/screenshot-mobile.png" width="180" alt="Aktuari home page on an iPhone"></p>

Built for **Build with CMC: API Hackathon Round 2** (DoraHacks, #BuildwithCMC), track Data and Visualisation.

| Required item | Where |
|---|---|
| Public GitHub repository | this repository |
| Working demo | https://aktuari.sasateguh.com, and `demo/run.sh` from a clean clone |
| Demo video | [▶ demo video, 80 s](https://youtu.be/jm8VGsyH4g4), recorded on 7 December 2026 |
| X post with #BuildwithCMC | [post on X](https://x.com/aimanmalib_/status/2129579455962358218), linking the [DoraHacks submission](https://dorahacks.io/buidl/53492) |
| CoinMarketCap endpoints used, named | [CoinMarketCap endpoints used](#coinmarketcap-endpoints-used) |
| Evidence of a real API call: code and response | [Evidence of real API calls](#evidence-of-real-api-calls), and the [receipts page](https://aktuari.sasateguh.com/resit/) |
| What the API made possible and where it got in the way | [FEEDBACK.md](FEEDBACK.md) |
| Track | Data and Visualisation |

New coins are listed every day. A buyer sees a price chart, never the base rate: how long do coins like this one usually
stay active? CoinMarketCap's catalogue already holds the answer. Its map endpoint lists active assets and assets that are
now inactive, with the dates of their first and last data. Spread across status flags and dates, the answer is hard to
read. A symbol does not help either: 33 different assets in the catalogue use the symbol PEPE.

Aktuari reads that catalogue through the CoinMarketCap API and turns it into a table, the way an actuary reads a
population. The home page opens with the census: every listed asset counted as active, inactive or untracked, by
the year CoinMarketCap added it. Each asset also belongs to the quarter CoinMarketCap added it, its primary tag and its chain. For every group the
site shows the share now inactive on CoinMarketCap, with a 95% Wilson interval, and it reports a finding only when two
groups of at least 500 assets differ by 10 points or more with intervals apart. Every asset has a page, untracked
ones included: it opens with how many of the assets added the same year are active today, then the share for its
quarter, tag and chain, and the status of the most similar assets. Every number links to the API calls behind it.

> **Not financial advice.** Aktuari reports what happened to past listings. It makes no price prediction, does not tell
> anyone to buy or sell, and labels no coin safe or unsafe. "Inactive on CoinMarketCap" is CoinMarketCap's status flag,
> not a claim that a project has ended.

## For judges: check it in 60 seconds

The [home page](https://aktuari.sasateguh.com) has a short "Check it in 60 seconds" list. The same path:

1. Read the headline. Each number links to the calls behind it.
2. Open the [method page](https://aktuari.sasateguh.com/kaedah/): every definition is printed from
   `config/aktuari.json`.
3. Open the [receipts page](https://aktuari.sasateguh.com/resit/): endpoint, parameters, time, credits and the SHA-256
   of each response.
4. Open a [finding](https://aktuari.sasateguh.com/dapatan/): two groups, their sizes, 95% intervals and the test behind
   the gap.
5. [Search](https://aktuari.sasateguh.com/cari/) a symbol, open an asset page and press **Show the live CoinMarketCap
   call**. The server calls `GET /v2/cryptocurrency/info` for that asset and returns the request (with
   `$CMC_API_KEY`, never the key), HTTP status, `credit_count`, time and the fields read. A repeat within the cache
   window returns the stored answer, labelled cached.

## Where it stands today

The live site runs on CoinMarketCap data, fetched with a key that started on the free Basic plan and has answered as the
Startup plan since 24 November 2026 (450,000 credits a month). The first real build went live on 23 November 2026; a
cron job refreshes it every night at 03:00 Malaysia time, so the numbers below move a little each day. They are from
the snapshot of 7 December 2026, 19:00 UTC.

- **Life table:** of every 1,000 assets that entered CoinMarketCap's monthly ranking, 398 were still ranked two years
  later (95% interval 393–404). 34,314 assets entered between June 2013 and December 2026; half had left the ranking
  within 18 months. From 164 monthly `listings/historical` snapshots, 2013-05-01 to 2026-12-01, read at full depth
  (ADR 0028, ADR 0031).
- **Survivorship bias, measured:** counted over only the 7,736 assets active on CoinMarketCap today, the same life
  table says 999 per 1,000 were still ranked two years later; counted over every asset, including the 25,779 that
  left, it is 398 (`/jadual-hayat/#survivorship`, ADR 0042).
- **By year of entry:** of the assets that entered in 2018, 760 per 1,000 were still ranked two years later; of those
  that entered in 2023, 256. Among assets that entered in 2021, 473 per 1,000 on Ethereum against 278 on BNB
  (log-rank p < 0.0001); in 2022, 410 against 228.
- **By rank and age:** of assets ranked #1–#100 in their first year in the ranking, 4.8% left it within the
  next 12 months (95% interval 3.6–6.4%); of those ranked #5,001 or lower, 57%. A walk-forward test, 2015 to 2025, puts
  20 of 148 yearly rates inside the forecast's 95% interval; 117 came in lower (ADR 0038). Each asset page opens
  with the rate for its own rank and age, or why it has none, next to two reference rates (ADR 0041).
- **Census:** CoinMarketCap lists 39,422 assets: 7,754 active, 1,751 inactive and 29,917 untracked. 7,754 of the
  39,422 are active today: 19.7% (95% interval 19.3–20.1%).
- **By year added:** for each year from 2014 to 2023, between 7.4% and 17.3% of that year's additions are active
  today. 910 of the 7,963 assets added in 2021 are active (11.4%); 1,800 of the 3,544 added in 2026 (50.8%).
- **Inactive or untracked:** the API changelog introduces untracked on 10 July 2019 (v1.15.0). 1,620 of the 1,751
  inactive assets were added before 2019; 28,485 of the 29,917 untracked assets were added in 2019 or later. Of the
  29,917 untracked assets, 24,680 were in a monthly ranking at least once and 5,237 never were.
- **Inactive share:** among assets that are active or inactive, 1,751 of 9,505 are inactive on CoinMarketCap: 18.4%
  (95% interval 17.7–19.2%). Untracked assets are listed without a market and are left out of this share.
- **Groups:** 32 quarters added, 9 tags and 10 chains have at least 100 active or inactive assets and get a share.
- **Findings:** the two life-table chain findings (above) and the fate finding (below) lead. Three pairs pass the
  same-year rule (two chain or two tag groups added in the same year, active out of every listed asset; ADR 0029). Of
  the assets added in 2022, 14.0% on Ethereum are active today (167 of 1,189) against 4.0% with no token platform (20
  of 505). The other two compare tags and sit under "Tags mostly mark tracked assets": 89.5% of active assets carry
  one of the 12 tags the method groups by, against 33.0% of untracked and 1.8% of inactive ones, so pairs with the
  "No listed tag" group are left out (ADR 0037). The older inactive-share pair sits under "Inactive is a label
  CoinMarketCap used before 2019".
- **Symbols:** 18,366 of the 39,422 listed assets share their symbol with another asset; 9 active assets use BTC.
- **One full fetch:** 407 calls and 396 credits on 7 December, one call at a time; the whole nightly refresh, from
  the first call to the new site, took 16 minutes.
- **Top 100 fate, from 2014:** `listings/historical` for 37 dates, 1 January and 1 July from 2014-01-01 and the
  first of each month since December 2025 (the 24 older dates: 24 calls, 24 credits on 27 November). Fate finding:
  of the top 100 of 2014-07-01, the oldest full top 100, 47 are inactive on CoinMarketCap today, 23 untracked or no
  longer listed and 30 active; 6 are still in the top 100 (catalogue of 2026-12-07). No top 100 from 2019-01-01 on
  holds an asset that is inactive today; of the top 100 of 2020-01-01, 25 are untracked or no longer listed.

Measurements: [`docs/TEST-RESULTS.md`](docs/TEST-RESULTS.md).

## Run it

Needs Docker only. No API key and no calls to CoinMarketCap: the site is built from bundled sample data.

```sh
git clone https://github.com/aimanmalib/aktuari && cd aktuari
demo/run.sh            # prints a local URL; Ctrl-C stops and removes the container
demo/run.sh --check    # start, check /, /ms/ and /api/bukti/24478, stop
```

In the demo, `/api/bukti/24478` returns a real keyless CoinMarketCap answer recorded on 2026-11-22 with its receipt,
labelled `"source": "cached"`, `"reason": "recorded"`.

With Python 3.12 and a key:

```sh
cp .env.example .env && chmod 600 .env      # put your key after CMC_API_KEY=
python -m aktuari ambil                     # fetch: map x3 statuses, info in batches of 100, listings
python -m aktuari kira                      # compute shares, groups, findings
python -m aktuari bina                      # build the static site into _site/
python -m aktuari layan                     # serve _site/ and /api/bukti/<id>
```

A full fetch costs about 396 credits. The monthly rankings are a separate, one-off fetch
(`python -m aktuari ambil --rankings`, capped at 15,000 credits in `config/aktuari.json`). `python -m aktuari ambil --dry-run` estimates the cost
without calling the API.

## CoinMarketCap endpoints used

| Endpoint | Parameters | What Aktuari reads |
|---|---|---|
| `GET /v1/cryptocurrency/map` | `listing_status` = `active`, `inactive`, `untracked`; `aux=platform,first_historical_data,last_historical_data,is_active,status` | the catalogue, status and the first and last data dates |
| `GET /v2/cryptocurrency/info` | `id` in batches of 100 (the proof button: one `id`) | `tags`, `category`, `platform`, `date_added` |
| `GET /v1/cryptocurrency/listings/historical` | `date` = 1 January and 1 July of each year 2014–2026 and the first of each of the last 12 months, within the plan's window; `limit=100` | past top 100s, for the fate table |
| `GET /v1/cryptocurrency/listings/historical` (rankings) | `date` = the first of every month, 2013-05-01 to 2026-12-01; `limit=5000`, paged with `start` | every ranked `id` each month, for the life table: 243 calls, 7,445 credits on 6 December, once |
| `GET /v3/cryptocurrency/listings/latest` (the v3 path, not `/v1/cryptocurrency/listings/latest`) | `limit=200` | current rank of the top 200; its status block differs from the other endpoints (see [FEEDBACK.md](FEEDBACK.md)) |
| `GET /v1/key/info` | none | plan and credit use, for the receipts and the credit budget |

The client is `aktuari/cmc.py`: Python standard library, one call at a time with a pause between calls, retry with
back-off on HTTP 429 and 5xx, and one receipt per HTTP response.

```python
headers = {"Accept": "application/json", "User-Agent": self._user_agent}
if self._key:
    headers[self._header] = self._key  # X-CMC_PRO_API_KEY, read from the environment only
request = urllib.request.Request(url, headers=headers, method="GET")
self._pace()
```

## Evidence of real API calls

Three answers from the keyless API, fetched on 2026-11-22 by `tools/keyless_fixtures.py` and cut to the fields Aktuari
reads. The receipts, with the SHA-256 of each full response, are in
[`tests/fixtures/keyless/SOURCE.md`](tests/fixtures/keyless/SOURCE.md).

`GET /public-api/v1/cryptocurrency/map?listing_status=inactive&limit=20&aux=…` (HTTP 200, response `f5a3dc3c979f…`):

```json
{"status": {"timestamp": "2026-11-22T16:05:30.110Z", "error_code": 0, "credit_count": 1},
 "data": [{"id": 7, "name": "Devcoin", "symbol": "DVC", "slug": "devcoin", "rank": null,
           "is_active": 0, "status": "inactive", "platform": null}, "…19 more"]}
```

`GET /public-api/v2/cryptocurrency/info?symbol=PEPE` (HTTP 200, response `b8125d8eb248…`, 33 assets under `PEPE`):

```json
{"status": {"timestamp": "2026-11-22T16:03:08.588Z", "error_code": 0, "credit_count": 1},
 "data": {"PEPE": [{"id": 24478, "name": "Pepe", "symbol": "PEPE", "date_added": "2023-04-17T06:18:08.000Z",
                    "date_launched": "2023-04-14T00:00:00.000Z", "category": "token",
                    "tags": ["memes", "ethereum-ecosystem", "…"],
                    "platform": {"id": "1027", "name": "Ethereum", "symbol": "ETH", "slug": "ethereum"}}, "…32 more"]}}
```

`GET /public-api/v3/cryptocurrency/listings/latest?limit=20` (HTTP 200, response `38e8e3d3c867…`):

```json
{"status": {"timestamp": "2026-11-22T16:04:38.584Z", "error_code": "0", "credit_count": 1},
 "data": [{"id": 1, "name": "Bitcoin", "symbol": "BTC", "cmc_rank": 1,
           "date_added": "2010-07-13T00:00:00.000Z", "tags": ["mineable", "pow", "…"]}, "…19 more"]}
```

Note the inactive row: without a key, `map` sends no first or last data date for inactive assets, while all 20 active
assets have both. The keyed answer is the same: 0 of 1,750 inactive assets carry either date. With no date for when an
asset became inactive, the inactive status has no lifetime to measure. Aktuari measures time in the monthly ranking
instead, from every monthly `listings/historical` ranking since 2013 (the life table,
[ADR 0031](docs/decisions/0031-life-table-from-monthly-rankings.md)), and reports the inactive share by group on one
date ([ADR 0004](docs/decisions/0004-no-inactive-dates-inactive-share.md)). The receipts of every keyed call behind the
live site are on the [receipts page](https://aktuari.sasateguh.com/resit/).

## Tests and measured results

Every number below is from [`docs/TEST-RESULTS.md`](docs/TEST-RESULTS.md), measured from 22 November to 8 December 2026.

| Check | Result |
|---|---|
| Unit tests (`make check`, offline) | 482 tests, OK, and the sample site builds in the same run (8 December) |
| Kaplan–Meier, Greenwood log-log bands and log-rank against `lifelines` 0.30.3 | largest difference 3.8e-15 over 4 data sets and 298 time points; kept for the day CoinMarketCap gives end dates |
| First keyed measurement (Basic plan) | 0 of 1,750 inactive assets carry a first or last data date; `listings/historical` reaches back 12 months |
| Nightly fetch and build on the server (7 December) | 407 calls, 396 credits, 39,422 of 39,422 assets received, 19,194 pages; 16 min from the first call to the new site live |
| Live site, 9 main pages | HTTP 200, `Cache-Control: no-cache, no-transform`, gzip; time to first byte p95 413 ms over 20 requests |
| Browser checks on the live site with CoinMarketCap data (Chromium 1440 light and dark, WebKit iPhone 13, WebKit 320 px) | 113 checks, 0 failed: no horizontal overflow, no clipped chart text, no console error, `PEPE` search, remembered language, proof button |
| Proof button | `/api/bukti/24478`: HTTP 200, a live keyed call, `credit_count` 1; after a restart or a refused call it answers from the stored receipt, labelled cached |
| Receipts page | 74,968 bytes of HTML (was 7,195,700), the newest 25 calls per endpoint; every call is in `/data/receipts.csv` |
| Keyless API | 9 calls: 5 answered, 4 refused with HTTP 429 `error_code` 1022 at 30 s spacing |
| Full history on the Startup plan | 24 older `listings/historical` dates asked: 24 HTTP 200, 24 credits; 36 dates from 2014-01-01 |
| Monthly rankings since 2013 (`tools/rankings_report.py`) | 164 of 164 dates, 243 pages, all HTTP 200, 736,800 rows; 7,445 credits from the receipts, equal to the change in `/v1/key/info`; cap 15,000 |
| Life table recount (`tools/recompute_lifetable.py`) | 243 of 243 stored pages match their receipts; 175 numbers recounted from the raw pages, 0 differences |
| Recount from the raw responses (`tools/recompute.py`) | 6,358 of 6,358 stored bodies match their receipts; 1,861 published numbers recounted with separate code, including the census, the findings and the fate finding, 0 differences |
| Numbers on finding pages linked to their receipts (`tools/receipt_links.py`) | 168 of 168 measured numbers on 4 pages; the other 8 are the "95%" of "95% CI" |
| Findings | 2 pass the life-table rule (log-rank p < 0.05, a gap of 10 points at two years), 1 is the fate finding and 3 pass the same-year rule; pairs with the "No listed tag" group are left out (ADR 0037); no threshold was changed to reach them |

## Limits

- **Inactive is not dead.** CoinMarketCap marks an asset inactive for reasons that include delisting from tracked
  markets. Some assets return to active; the tables count and report them. The method page says this in full.
- **Untracked since 2019.** The API changelog adds untracked as a third status on 10 July 2019 (v1.15.0). Most
  assets added since then that are no longer active are untracked, not inactive, so the inactive share reads low for
  recent quarters. The census counts all three statuses; the inactive share keeps untracked apart.
- **Time ranked, not time alive.** CoinMarketCap gives no date for when an asset became inactive. The life table
  measures something else: months in the monthly ranking, from the first snapshot that lists an asset to the month
  after the last, counted as an exit only when it is missing from the last 3 snapshots. An asset can leave the ranking
  and still be active, and one snapshot a month misses shorter spells. The census and the inactive share are
  counted on one date, so old years have had longer to go inactive.
- **Tag findings.** Tags mostly mark tracked assets (89.5% of active assets carry a listed tag, 33.0% of untracked,
  1.8% of inactive), so the two tag pairs that pass the rule can partly reflect how tags are given. The findings page
  shows the coverage table next to them.
- **History depends on the plan.** `listings/historical` reaches back to 2013 on the Startup plan and 12 months on the
  free Basic plan. The older dates and the monthly rankings were fetched once on Startup and are kept; a Basic key
  would not get them again. The nightly refresh does not fetch the rankings; the life table ends at 2026-12-01.
  CoinMarketCap ranked 69 assets on 2014-01-01, so the fate finding starts at 2014-07-01, the oldest full top 100.
- **Groups need size.** A share is shown only for a group with at least 100 assets, and a finding needs 500 in each
  group (`config/aktuari.json`).
- **No raw data.** The site and the CSV downloads carry derived statistics only, never a copy of the catalogue.

## How it is built

Python 3.12 standard library only: no runtime dependencies and no build step for the site, which is plain HTML, CSS,
SVG charts drawn on the server and a small vanilla script for search. SQLite stores the receipts. One Docker container
serves the site behind Traefik; a host cron job refreshes the data at 03:00 Malaysia time. Decisions are recorded in
[`docs/decisions/`](docs/decisions/), each with a rollback. Changeable values live in `config/aktuari.json`; interface
text in `locales/en.json` and `locales/ms.json`.

## Prior work

Lists of "dead coins" have been published before. Aktuari differs in four ways: it uses CoinMarketCap's own catalogue
through the API, it reports the census, the inactive share and time in the monthly ranking with confidence intervals
by year added, tag and chain, it answers
for any single asset through search, and it keeps a receipt for every call.

## Licence

MIT, see [`LICENSE`](LICENSE). Typeface and data notices are in [`NOTICE.md`](NOTICE.md).
Data: [CoinMarketCap API](https://coinmarketcap.com/api/).

## Work with Sasa Teguh

I built this project. I run [Sasa Teguh](https://sasateguh.com), a studio in Malaysia that builds websites found on Google and in AI answers, and sets up systems like this one for businesses.

[Book a call](https://sasateguh.com/book) · hello@sasateguh.com · [More from Sasa Teguh](https://github.com/sasateguh)
