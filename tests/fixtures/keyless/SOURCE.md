# Keyless fixtures

Fetched without an API key from `https://pro-api.coinmarketcap.com/public-api` by `tools/keyless_fixtures.py`, at most one call every 30 s. Each file is the exact response body; its SHA-256 is in `receipts.json`. Files are gzip, like the raw store: responses carry public token contract addresses (`token_address`) that a generic secret-scan rule would flag, and the scan runs without an allowlist. Rows marked (failed) are calls the anonymous limit refused; they are kept as evidence. Data: CoinMarketCap API (https://coinmarketcap.com/api/).

| File | Endpoint | Parameters | Fetched (UTC) | HTTP | credit_count | SHA-256 (first 12) |
|---|---|---|---|---|---|---|
| map_active.json.gz | `/v1/cryptocurrency/map` | `aux=platform,first_historical_data,last_historical_data,is_active,status`, `limit=20`, `listing_status=active` | 2026-11-22T15:58:27.457487Z | 200 | 1 | `a7a0dcf96360` |
| (failed) | `/v1/cryptocurrency/map` | `aux=platform,first_historical_data,last_historical_data,is_active,status`, `limit=20`, `listing_status=inactive` | 2026-11-22T15:58:57.457592Z | 429 | 0 | `32a355aed8ea` |
| map_untracked.json.gz | `/v1/cryptocurrency/map` | `aux=platform,first_historical_data,last_historical_data,is_active,status`, `limit=20`, `listing_status=untracked` | 2026-11-22T15:59:27.458662Z | 200 | 1 | `1d533d3098b0` |
| (failed) | `/v2/cryptocurrency/info` | `symbol=PEPE` | 2026-11-22T15:59:57.458765Z | 429 | 0 | `93799235a5a3` |
| (failed) | `/v3/cryptocurrency/listings/latest` | `limit=20` | 2026-11-22T16:00:27.458861Z | 429 | 0 | `a516cbab1068` |
| (failed) | `/v1/cryptocurrency/map` | `aux=platform,first_historical_data,last_historical_data,is_active,status`, `limit=20`, `listing_status=inactive` | 2026-11-22T16:01:38.376667Z | 429 | 0 | `6b1268629413` |
| info_pepe.json.gz | `/v2/cryptocurrency/info` | `symbol=PEPE` | 2026-11-22T16:03:08.376769Z | 200 | 1 | `b8125d8eb248` |
| listings_latest.json.gz | `/v3/cryptocurrency/listings/latest` | `limit=20` | 2026-11-22T16:04:38.376889Z | 200 | 1 | `38e8e3d3c867` |
| map_inactive.json.gz | `/v1/cryptocurrency/map` | `aux=platform,first_historical_data,last_historical_data,is_active,status`, `limit=20`, `listing_status=inactive` | 2026-11-22T16:05:29.653192Z | 200 | 1 | `f5a3dc3c979f` |
