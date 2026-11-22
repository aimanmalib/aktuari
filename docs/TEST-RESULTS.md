# Test results

Measured numbers only, including the ones below target. Each section names the command that produced it.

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

## Unit tests (offline gate)

Command: `make check` on the host, 2026-11-22: 53 tests, OK, 15 s wall time (limit 60 s, H3).
