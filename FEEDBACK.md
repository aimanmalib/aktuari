# Feedback on the CoinMarketCap API

Written while building Aktuari for Build with CMC: API Hackathon Round 2. Every number below comes from a recorded response: the receipts are in `tests/fixtures/keyless/receipts.json` (endpoint, parameters without any key, UTC time, HTTP status, `credit_count`, SHA-256 of the response as received). The short receipt hashes below are the first 12 characters of that SHA-256.

So far these are keyless calls to `https://pro-api.coinmarketcap.com/public-api`, made on 2026-11-22 between 15:58 and 16:06 UTC: 9 calls, 5 answered with HTTP 200 and 4 refused with HTTP 429. The points about missing fields will be measured again with an API key, and this file will say so when they are.

Each point comes with a `curl` command to reproduce it. Keyless commands need no key. Keyed commands read the key from `$CMC_API_KEY`; set it in your shell first.

## What the API made possible

### The whole catalogue, including assets that are no longer listed

`/v1/cryptocurrency/map` takes `listing_status=inactive` and `listing_status=untracked`, not only `active`. That is what makes a survival table possible at all: an analysis that only sees live assets cannot count the ones that stopped. In our keyless sample, each of the three statuses returned 20 assets for `limit=20` (receipts `a7a0dcf96360`, `f5a3dc3c979f`, `1d533d3098b0`).

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v1/cryptocurrency/map?listing_status=inactive&limit=20&aux=platform,first_historical_data,last_historical_data,is_active,status"
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/map?listing_status=inactive&limit=5000&aux=platform,first_historical_data,last_historical_data,is_active,status"
```

### Birth and last-seen dates in one call

With `aux=first_historical_data,last_historical_data`, `map` gives the first and last date CoinMarketCap holds data for each asset. For active assets this was complete: 20 of 20 had both dates (receipt `a7a0dcf96360`). Aktuari uses `first_historical_data` as the date an asset entered the catalogue.

### Every asset that shares a symbol

`/v2/cryptocurrency/info?symbol=PEPE` returned 33 distinct assets under the one symbol, each with its own `id`, `date_added`, `tags` and `platform` (receipt `b8125d8eb248`). Aktuari's search shows all of them side by side instead of guessing which one a visitor means, and the live proof button on each asset page repeats the `info` call for that asset's `id`.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v2/cryptocurrency/info?symbol=PEPE"
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v2/cryptocurrency/info?symbol=PEPE"
```

### A credit count on every response

Every successful response carried `status.credit_count` (1 for each of the 5 keyless calls that succeeded). Aktuari writes it into a receipt for each call, so the cost of a full refresh can be added up from the receipts instead of estimated.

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

### No dates for inactive and untracked assets in the keyless sample

The same `aux` that gave dates for 20 of 20 active assets gave them for 0 of 20 inactive assets and 0 of 20 untracked assets: the `first_historical_data` and `last_historical_data` keys were absent, not null (receipts `f5a3dc3c979f`, `1d533d3098b0`). For a survival table, the date an asset stopped is exactly the number that matters, and it is missing for the assets that stopped. We will measure the same call with a key; if the dates are still absent, Aktuari reports the inactive share for each cohort instead of a lifetime, and says so on the method page.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v1/cryptocurrency/map?listing_status=untracked&limit=20&aux=platform,first_historical_data,last_historical_data,is_active,status"
curl -s -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" "https://pro-api.coinmarketcap.com/v1/cryptocurrency/map?listing_status=inactive&limit=20&aux=first_historical_data,last_historical_data"
```

### `info` does not say whether an asset is active

None of the 33 assets returned by `/v2/cryptocurrency/info?symbol=PEPE` carried `is_active` or `status` (receipt `b8125d8eb248`). To tell a visitor which of the 33 are still listed, the answer has to be joined with three `map` calls, one for each listing status.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v2/cryptocurrency/info?symbol=PEPE" | python3 -c "import json,sys; print([sorted(a) for a in json.load(sys.stdin)['data']['PEPE']][:3])"
```

### `date_launched` is sometimes absent

4 of the 33 PEPE assets had no `date_launched` key; all 33 had `date_added` (receipt `b8125d8eb248`). Aktuari does not use `date_launched` for that reason.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v2/cryptocurrency/info?symbol=PEPE" | python3 -c "import json,sys; d=json.load(sys.stdin)['data']['PEPE']; print(len(d), sum('date_launched' not in a for a in d))"
```

### The status block differs on `/v3/cryptocurrency/listings/latest`

On `/v3/cryptocurrency/listings/latest`, `status.error_code` was the string `"0"` and `status.error_message` an empty string; the four other endpoints we called returned the integer `0` and `null`, and only they included `status.notice` (receipt `38e8e3d3c867`). A client that checks `error_code == 0` treats a successful v3 response as an error. Aktuari's client converts the code to a number before comparing.

```sh
curl -s "https://pro-api.coinmarketcap.com/public-api/v3/cryptocurrency/listings/latest?limit=20" | python3 -c "import json,sys; print(json.load(sys.stdin)['status'])"
curl -s "https://pro-api.coinmarketcap.com/public-api/v1/cryptocurrency/map?limit=1" | python3 -c "import json,sys; print(json.load(sys.stdin)['status'])"
```
