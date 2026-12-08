# Feedback on the CoinMarketCap API

Written while building Aktuari for Build with CMC: API Hackathon Round 2. Every number below comes from a recorded response: the receipts are in `tests/fixtures/keyless/receipts.json` (keyless) and `docs/receipts/p0-2026-11-23.json` (with a key) (endpoint, parameters without any key, UTC time, HTTP status, `credit_count`, SHA-256 of the response as received). The short receipt hashes below are the first 12 characters of that SHA-256.

Two sets of calls. Keyless calls to `https://pro-api.coinmarketcap.com/public-api` on 2026-11-22 between 15:58 and 16:06 UTC: 9 calls, 5 answered with HTTP 200 and 4 refused with HTTP 429. Calls with a free (Basic) API key on 2026-11-23 between 08:24 and 08:25 UTC: 15 calls, 14 answered with HTTP 200 and 1 refused with HTTP 400, 3 credits in all. The points about missing fields were first seen keyless and then measured again with the key over the whole catalogue.

Each point comes with a `curl` command to reproduce it. Keyless commands need no key. Keyed commands read the key from `$CMC_API_KEY`; set it in your shell first.

## What the API made possible

### The whole catalogue, including assets that are no longer listed

`/v1/cryptocurrency/map` takes `listing_status=inactive` and `listing_status=untracked`, not only `active`. That is what makes a survival table possible at all: an analysis that only sees live assets cannot count the ones that stopped. In our keyless sample, each of the three statuses returned 20 assets for `limit=20` (receipts `a7a0dcf96360`, `f5a3dc3c979f`, `1d533d3098b0`). With a key, paging through every status gave 7,890 active, 1,750 inactive and 29,709 untracked assets (receipts `07e7c6cf6712`, `5cf6d6654000`, `02c17d1824b5`, `88a4f80e71ce`).

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v1/cryptocurrency/map?listing_status=inactive&limit=20&aux=platform,first_historical_data,last_historical_data,is_active,status"
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/map?listing_status=inactive&limit=5000&aux=platform,first_historical_data,last_historical_data,is_active,status"
```

### Birth and last-seen dates in one call

With `aux=first_historical_data,last_historical_data`, `map` gives the first and last date CoinMarketCap holds data for each asset. For active assets this was complete: 20 of 20 had both dates (receipt `a7a0dcf96360`). Aktuari planned to date assets by `first_historical_data`; because inactive assets have no such date (below), it dates every asset by `date_added` from `info` instead.

### Every asset that shares a symbol

`/v2/cryptocurrency/info?symbol=PEPE` returned 33 distinct assets under the one symbol, each with its own `id`, `date_added`, `tags` and `platform` (receipt `b8125d8eb248`). Aktuari's search shows all of them side by side instead of guessing which one a visitor means, and the live proof button on each asset page repeats the `info` call for that asset's `id`.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v2/cryptocurrency/info?symbol=PEPE"
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v2/cryptocurrency/info?symbol=PEPE"
```

### Every monthly ranking since 2013

On the Startup plan, `/v1/cryptocurrency/listings/historical` answered for the first day of every month from 2013-05-01 to 2026-12-01: 164 of 164 dates, 243 pages of up to 5,000 rows with `start`, 736,800 rows, all HTTP 200, 7,445 credits in all (receipt of the paging probe `4e64ad25340c`). That is enough to follow each `id` in and out of the ranking month by month, which is how Aktuari builds its life table: of every 1,000 assets that entered the ranking, 398 were still ranked two years later.

```sh
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/listings/historical?date=2022-01-01&limit=5000&start=5001" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['status']['credit_count'], len(d['data']))"
```

### A credit count on every response

Every successful response carried `status.credit_count` (1 for each of the 5 keyless calls that succeeded). With a key, each of the 9 `map` pages of up to 5,000 assets was charged 0 credits and each `info` call for 100 ids 1 credit (receipts `07e7c6cf6712`, `83a0ec6de709`), so reading the whole catalogue costs next to nothing. Aktuari writes it into a receipt for each call, so the cost of a full refresh can be added up from the receipts instead of estimated.

### Keyless access for offline tests

The `/public-api` surface let us record small real responses before we had a key. The test suite runs offline against those recordings, and the offline demo serves them, labelled as recorded.

## Where it got in the way

### The anonymous limit refused calls spaced 30 seconds apart

On the first keyless run, five calls 30 seconds apart: calls 2, 4 and 5 were refused with HTTP 429 and `error_code` 1022, "You've reached the limit for anonymous access. Sign in to activate a free API plan or upgrade for higher limits." (receipts `32a355aed8ea`, `93799235a5a3`, `a516cbab1068`). A second run with 90 seconds between calls was refused on its first call (receipt `6b1268629413`, 71 seconds after the previous refusal) and answered on the next two; a third run of one call was answered. The refusal does not say how long to wait, so a client can only back off and guess. Suggestion: name the anonymous limit in the error message or send a `Retry-After` header.

```sh
for i in 1 2 3 4 5; do
  curl -s -o /dev/null -D - "https://pro-api.coinmarketcap.com/public-api/v1/cryptocurrency/map?limit=20" | head -n 1
  sleep 30
done
```

### No dates for inactive and untracked assets

The same `aux` that gave dates for 20 of 20 active assets gave them for 0 of 20 inactive assets and 0 of 20 untracked assets: the `first_historical_data` and `last_historical_data` keys were absent, not null (receipts `f5a3dc3c979f`, `1d533d3098b0`). With a key over the whole catalogue it was the same: 7,889 of 7,890 active assets had both dates, 0 of 1,750 inactive assets and 1 of 29,709 untracked assets had them (receipts `02c17d1824b5`, `88a4f80e71ce`). For a survival table, the date an asset stopped is exactly the number that matters, and it is missing for the assets that stopped. Aktuari therefore measures time in CoinMarketCap's monthly ranking instead, from 164 monthly listings/historical rankings, and reports the inactive share for each cohort on one date. The method page says so.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v1/cryptocurrency/map?listing_status=untracked&limit=20&aux=platform,first_historical_data,last_historical_data,is_active,status"
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/map?listing_status=inactive&limit=20&aux=first_historical_data,last_historical_data"
```

### Inactive or untracked depends on when the asset was added

The changelog introduces untracked on 10 July 2019 (v1.15.0) as a third listing state between active and inactive. The catalogue shows what that means in practice. Of the 1,751 inactive assets, 1,620 were added before 2019. Of the 29,913 untracked assets, 28,481 were added in 2019 or later (the `map` snapshot of 6 December 2026). The historical rankings show the same split: of the top 100 on 1 January 2020, none is inactive today and 25 are untracked or no longer listed.

A client that reads only `listing_status=inactive` therefore counts almost nothing added after 2018. Suggestion: say on the `map` endpoint page that most assets that leave active stay untracked, and return the date of the change.

```sh
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/map?listing_status=untracked&limit=5000&aux=status,is_active"
```

### Tags mostly mark tracked assets

Tags from `/v2/cryptocurrency/info` cover the listing statuses very unevenly. Of the 7,754 active assets, 6,938 (89.5%) carry one of the 12 tags Aktuari groups by; of the 29,917 untracked assets, 9,866 (33.0%); of the 1,751 inactive assets, 32 (1.8%) (the `map` and `info` snapshot of 7 December 2026). Within one year added the gap stays: of the assets added in 2022, 83.0% of the active ones carry such a tag and 9.4% of the untracked ones.

A comparison of tag groups is therefore partly a comparison of tracking. Aktuari leaves the "No listed tag" group out of its findings and shows the coverage table next to the tag pairs that remain. Suggestion: say whether tags are maintained for untracked and inactive assets, or return the date a tag was last reviewed. The calls below count how many of the first 100 untracked assets carry any tag at all:

```sh
ids=$(curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/map?listing_status=untracked&limit=100" | python3 -c "import json,sys; print(','.join(str(a['id']) for a in json.load(sys.stdin)['data']))")
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v2/cryptocurrency/info?id=$ids" | python3 -c "import json,sys; d=json.load(sys.stdin)['data']; print(len(d), sum(bool(a.get('tags')) for a in d.values()))"
```

### `info` does not say whether an asset is active

None of the 33 assets returned by `/v2/cryptocurrency/info?symbol=PEPE` carried `is_active` or `status` (receipt `b8125d8eb248`). To tell a visitor which of the 33 are still listed, the answer has to be joined with three `map` calls, one for each listing status.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v2/cryptocurrency/info?symbol=PEPE" | python3 -c "import json,sys; print([sorted(a) for a in json.load(sys.stdin)['data']['PEPE']][:3])"
```

### `date_launched` is sometimes absent

4 of the 33 PEPE assets had no `date_launched` key; all 33 had `date_added` (receipt `b8125d8eb248`). With a key, in an `info` sample of 100 ids from each status, `date_launched` was present for 60 active, 3 inactive and 68 untracked assets, and `date_added` for all 300 (receipts `83a0ec6de709`, `1306d65dc3ad`, `b388a944485c`). Aktuari does not use `date_launched` for that reason.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v2/cryptocurrency/info?symbol=PEPE" | python3 -c "import json,sys; d=json.load(sys.stdin)['data']['PEPE']; print(len(d), sum('date_launched' not in a for a in d))"
```

### The status block differs on `/v3/cryptocurrency/listings/latest`

On `/v3/cryptocurrency/listings/latest`, `status.error_code` was the string `"0"` and `status.error_message` an empty string; the four other endpoints we called returned the integer `0` and `null`, and only they included `status.notice` (receipt `38e8e3d3c867`). A client that checks `error_code == 0` treats a successful v3 response as an error. Aktuari's client converts the code to a number before comparing.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v3/cryptocurrency/listings/latest?limit=20" | python3 -c "import json,sys; print(json.load(sys.stdin)['status'])"
curl -s "https://pro-api.coinmarketcap.com/public-api/v1/cryptocurrency/map?limit=1" | python3 -c "import json,sys; print(json.load(sys.stdin)['status'])"
```

### One symbol, many assets

`/v2/cryptocurrency/info?symbol=BTC` returned 14 assets (receipt `1951c202b85f`), and 9 of them are active in the `map` snapshot of 6 December 2026. Across the catalogue, 5,833 symbols are used by more than one asset, and 1,817 of the 7,756 active assets share their symbol with another active asset. A client that looks an asset up by symbol can get the wrong one. Aktuari uses `id` everywhere and shows every asset that shares a symbol side by side (the symbols page counts them). Suggestion: say on the `info` and `quotes` pages that `symbol` is not unique.

```sh
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v2/cryptocurrency/info?symbol=BTC" | python3 -c "import json,sys; print(len(json.load(sys.stdin)['data']['BTC']))"
```

### No platform does not mean a native coin

333 listed assets have names that end in "(Derivatives)" and no `platform`: 327 added in 2026 and 6 in 2025, 313 of them active (the `map` snapshot of 6 December 2026). A client that treats a missing platform as a coin with its own chain counts them as native coins. Aktuari now keeps them in their own group and calls the rest "No token platform". Suggestion: a `category` value for these listings.

```sh
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/map?listing_status=active&start=1&limit=5000" | python3 -c "import json,sys; d=json.load(sys.stdin)['data']; print(sum(1 for a in d if a['name'].endswith('(Derivatives)') and not a.get('platform')))"
```

### No row count on `listings/historical`

No `listings/historical` answer carries `status.total_count`, so the only way to know how many rows a date has is to page until a short page. That is not reliable either: for 2023-05-01, 2023-08-01, 2023-09-01 and 2023-11-01, the first page held 4,998 or 4,999 rows although its highest `cmc_rank` was 5,000 and a second page followed, and for 2024-08-01 the ranks run to 10,070 over 9,000 rows. Aktuari ends a date only on an empty page, or on a short page whose highest rank is below the end of the page. Suggestion: return the number of rows for the date in `status`.

```sh
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/listings/historical?date=2023-05-01&limit=5000&start=1" | python3 -c "import json,sys; d=json.load(sys.stdin); print(sorted(d['status']), len(d['data']), max(r['cmc_rank'] for r in d['data']))"
```

### A plan limit comes back as a bad request

`/v1/cryptocurrency/listings/historical?date=2014-01-01` with a Basic key returned HTTP 400 with `error_code` 400 and the message "Your plan allows 12 months of historical access. Please upgrade your plan or choose a startDate that is newer than 2025-11-22." (receipt `cc6292076908`). The message is clear, but the code is the generic one for a malformed request, not one of the plan codes such as 1006, so a client cannot tell "your request is wrong" from "your plan does not cover this" without reading the text. The message also names `startDate`, while the parameter in the request, as documented for this endpoint, is `date`.

```sh
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/listings/historical?date=2014-01-01&limit=5" | python3 -c "import json,sys; print(json.load(sys.stdin)['status'])"
```
