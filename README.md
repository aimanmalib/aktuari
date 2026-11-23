<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Aktuari"></p>

<h1 align="center">Aktuari</h1>

<p align="center"><a href="https://github.com/aimanmalib/aktuari/actions/workflows/ci.yml"><img src="https://github.com/aimanmalib/aktuari/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="https://github.com/aimanmalib/aktuari/blob/main/LICENSE"><img src="https://img.shields.io/github/license/aimanmalib/aktuari" alt="Licence: MIT"></a></p>

<p align="center"><b>Mortality tables for every coin CoinMarketCap has ever tracked.</b> · <i>Jadual mortaliti untuk setiap syiling yang pernah dijejak CoinMarketCap.</i><br>
<a href="https://aktuari.sasateguh.com"><b>live site</b></a> · <a href="#check-it-in-60-seconds">60-second check</a> · <a href="#run-it">run it</a> · <a href="#coinmarketcap-endpoints-used">endpoints</a> · <a href="#evidence-of-real-api-calls">API evidence</a> · <a href="#limits">limits</a> · <a href="README.ms.md">Bahasa Melayu</a><br>
Built in Malaysia by <a href="https://aimanmalib.com">Aiman Malib</a> · <a href="https://sasateguh.com">Sasa Teguh</a></p>

<p align="center"><img src="docs/images/screenshot-desktop.png" width="640" alt="Aktuari home page on desktop: headline numbers, a search box and the survival curve"> <img src="docs/images/screenshot-mobile.png" width="180" alt="Aktuari home page on an iPhone"></p>

Built for **Build with CMC: API Hackathon Round 2** (DoraHacks, #BuildwithCMC), track Data and Visualisation.

New coins are listed every day. A buyer sees a price chart, never the base rate: how long do coins like this one usually
stay active? CoinMarketCap's catalogue already holds the answer. Its map endpoint lists active assets and assets that are
now inactive, with the dates of their first and last data. Spread across status flags and dates, the answer is hard to
read. A symbol does not help either: 33 different assets in the catalogue use the symbol PEPE.

Aktuari reads that catalogue through the CoinMarketCap API and turns it into survival tables, the way an actuary reads
a population. Each asset is born on its first data point. It "dies" when CoinMarketCap marks it inactive, at its last
data point. Assets still active are censored at the snapshot. The site draws Kaplan–Meier curves with 95% confidence
bands for every quarter of birth, for the most common tags and for each chain, compares groups with a log-rank test,
and shows what became of each year's top 100. You can search any asset and see the chance that its group was still
active 12 and 24 months after birth, and the fate of the 10 most similar assets. Every number links to the API calls
behind it.

> **Not financial advice.** Aktuari reports what happened to past listings. It makes no price prediction, does not tell
> anyone to buy or sell, and labels no coin safe or unsafe. "Inactive on CoinMarketCap" is CoinMarketCap's status flag,
> not a claim that a project has ended.

## Where it stands today

The live site and the offline demo run on a **sample build**: a synthetic catalogue of 5,000 assets made for offline
testing, labelled as such on every page. The CoinMarketCap API key for this entry has not reached the server yet. When
it does, the daily refresh fetches the full catalogue and the same pages fill with CoinMarketCap data. Until then, the
only real CoinMarketCap answers in this repository are the keyless calls listed under
[Evidence of real API calls](#evidence-of-real-api-calls).

## Check it in 60 seconds

The [home page](https://aktuari.sasateguh.com) opens with a short "Check it in 60 seconds" list. The same path:

1. Read the headline. Each number links to the calls behind it.
2. Open the [method page](https://aktuari.sasateguh.com/kaedah/): every definition is printed from
   `config/aktuari.json`.
3. Open the [receipts page](https://aktuari.sasateguh.com/resit/): endpoint, parameters, time, credits and the SHA-256
   of each response.
4. Open a [finding](https://aktuari.sasateguh.com/dapatan/): two groups, their sizes, 95% intervals and the test behind
   the gap.
5. [Search](https://aktuari.sasateguh.com/cari/) a symbol, open an asset page and press **Show the live CoinMarketCap
   call**. The server calls `GET /v2/cryptocurrency/info` for that asset and returns the request (with
   `$CMC_API_KEY`, never the key), HTTP status, `credit_count`, time and the fields read. Until the key is on the
   server, it returns the recorded keyless answer for the 33 PEPE assets, labelled cached, and HTTP 503 for the rest.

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
python -m aktuari kira                      # compute curves, groups, findings
python -m aktuari bina                      # build the static site into _site/
python -m aktuari layan                     # serve _site/ and /api/bukti/<id>
```

The fetch and compute steps for the full catalogue are the next part of the build and run once the key is on the
server; the site build and server already run from the sample model.

## CoinMarketCap endpoints used

| Endpoint | Parameters | What Aktuari reads |
|---|---|---|
| `GET /v1/cryptocurrency/map` | `listing_status` = `active`, `inactive`, `untracked`; `aux=platform,first_historical_data,last_historical_data,is_active,status` | the catalogue, status and the first and last data dates |
| `GET /v2/cryptocurrency/info` | `id` in batches of 100 (the proof button: one `id`) | `tags`, `category`, `platform`, `date_added` |
| `GET /v1/cryptocurrency/listings/historical` | `date` = 1 January and 1 July of each year 2014–2026, `limit=100` | each year's top 100, for the fate table |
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
assets have both. The keyed answer decides which definition of birth and death the full tables use.

## Tests and measured results

Every number below is from [`docs/TEST-RESULTS.md`](docs/TEST-RESULTS.md), measured on 22 and 23 November 2026.

| Check | Result |
|---|---|
| Unit tests (`make check`, offline) | 172 tests, OK; the sample site (10,146 pages) builds in the same run, 26 s on the build host |
| Kaplan–Meier, Greenwood log-log bands and log-rank against `lifelines` 0.30.3 | largest difference 3.8e-15 over 4 data sets and 298 time points; `lifelines` is used only to make the reference fixture |
| Live site, 7 main pages | HTTP 200, `Cache-Control: no-cache, no-transform`, gzip; time to first byte p95 277 ms over 20 requests |
| Browser checks on the live site (Chromium 1440 light and dark, WebKit iPhone 13, WebKit 320 px) | 107 checks, 0 failed: no horizontal overflow, no unexpected console error, search, remembered language |
| Keyless API | 9 calls: 5 answered, 4 refused with HTTP 429 `error_code` 1022 at 30 s spacing |
| First keyed measurement (23 November, Basic plan) | 7,890 active, 1,750 inactive, 29,709 untracked assets; 0 of the 1,750 inactive assets carry a date; 15 calls, 3 credits |

Not measured yet: the proof button with a keyed answer and the findings from CoinMarketCap data. Because no inactive
asset carries a date, the site will report the share of each cohort that is inactive rather than a lifetime curve
([ADR 0004](docs/decisions/0004-no-inactive-dates-inactive-share.md)).

## Limits

- **Inactive is not dead.** CoinMarketCap marks an asset inactive for reasons that include delisting from tracked
  markets. Some assets return to active; the tables count and report them. The method page says this in full.
- **Sample data today.** Until the key is on the server, every chart and finding on the site comes from the synthetic
  catalogue, and the site says so on every page.
- **History depends on the plan.** `listings/historical` reaches back to 2013 on the Startup plan given to hackathon
  entrants and one year on the free Basic plan. If the upgrade does not arrive, the fate table covers one year.
- **Groups need size.** A curve is drawn only for a group with at least 100 assets (`config/aktuari.json`).
- **No raw data.** The site and the CSV downloads carry derived statistics only, never a copy of the catalogue.

## How it is built

Python 3.12 standard library only: no runtime dependencies and no build step for the site, which is plain HTML, CSS,
SVG charts drawn on the server and a small vanilla script for search. SQLite stores the receipts. One Docker container
serves the site behind Traefik; a host cron job refreshes the data at 03:00 Malaysia time. Decisions are recorded in
[`docs/decisions/`](docs/decisions/), each with a rollback. Changeable values live in `config/aktuari.json`; interface
text in `locales/en.json` and `locales/ms.json`.

## Prior work

Lists of "dead coins" have been published before. Aktuari differs in four ways: it uses CoinMarketCap's own catalogue
through the API, it builds survival curves with confidence bands by cohort, tag and chain, it answers for any single
asset through search, and it keeps a receipt for every call.

## AI disclosure

Claude Code wrote most of the code and documentation in this repository, under my direction and review. The narration
in the demo video uses an ElevenLabs clone of my own voice. The product itself uses no language model: every number is
computed by the code in `aktuari/` from CoinMarketCap data.

## Licence

MIT, see [`LICENSE`](LICENSE). Typeface and data notices are in [`NOTICE.md`](NOTICE.md).
Data: [CoinMarketCap API](https://coinmarketcap.com/api/).

## Work with Sasa Teguh

I built this project. I run [Sasa Teguh](https://sasateguh.com), a studio in Malaysia that builds websites found on Google and in AI answers, and sets up systems like this one for businesses.

[Book a call](https://sasateguh.com/book) · hello@sasateguh.com · [More from Sasa Teguh](https://github.com/sasateguh)
