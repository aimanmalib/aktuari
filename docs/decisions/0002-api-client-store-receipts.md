# 0002 — CoinMarketCap client, local store and receipts

Status: accepted · 2026-11-22

## Context

Every number Aktuari publishes must trace back to a real CoinMarketCap response (PRD K12, H6). The key must never
leak into the repository, logs or the site. Before the API key arrives, test data can only come from the keyless
`/public-api` surface, whose anonymous limit is small and not documented as a number.

## Decision

- **`aktuari/cmc.py`**: one `Client` on `urllib`. The key comes only from the environment variable named in config
  (`api.key_env`) and is sent only as the `api.key_header` header. Without a key the client switches to
  `api.keyless_base_url`. Calls are paced (`api.keyed_min_interval_seconds` / `api.keyless_min_interval_seconds`) and a
  keyless client stops itself after `api.keyless_max_calls_per_run` calls without sending more.
- **Retries**: statuses in `api.retry.statuses` (and network errors) are retried with exponential back-off, honouring
  `Retry-After` when it is longer. Error codes in `api.retry.stop_error_codes` (daily or monthly limit, anonymous
  limit 1022) are not retried: waiting seconds does not lift them.
- **One receipt per HTTP exchange, retries included** (`aktuari/receipts.py`): endpoint, parameters with secret-looking
  names dropped, UTC send time, HTTP status, `credit_count`, `error_code`, `error_message`, SHA-256 and size of the
  stored body, mode, attempt number. A body that echoes the key is stored with the key replaced, and the hash is of
  that stored body.
- **Store** (`aktuari/store.py`): receipts in SQLite at `paths.database`; each raw body gzip-compressed under
  `paths.raw_dir/<endpoint>/<time>-<attempt>.json.gz`. `read_raw` refuses a body whose hash no longer matches its
  receipt. Both live under `data/`, which git ignores; raw bodies are never published.
- **Keyless fixtures** (`tools/keyless_fixtures.py`): the calls listed in `fixtures.keyless`, fetched without a key into
  `tests/fixtures/keyless/` with `receipts.json` and `SOURCE.md`. Refused calls stay in `receipts.json` as evidence;
  `--only` refetches just the missing ones and `--interval` slows the pace (never below config). A fixture keeps only
  the fields Aktuari reads (`fixtures.keep_fields`, `fixtures.keep_platform_fields`) plus the full `status` envelope:
  the repository carries as little raw CoinMarketCap data as possible (PRD K18), and public token contract addresses,
  which the generic secret-scan rule flags, never enter it, so the scan needs no allowlist. The receipt keeps the
  SHA-256 of the full response as received; `fixture_sha256` is of the committed file.
- **Tests** use a scripted local HTTP server (`tests/cmc_fake.py`) and a fake clock: no network, no waiting.

## Measured on 2026-11-22 (keyless, from this host)

At 30 s spacing the anonymous limit refused calls 2, 4 and 5 of 5 (HTTP 429, `error_code` 1022), so the limit is not a
simple per-minute rate; the missing fixtures came in two later runs. With `aux=…first_historical_data,
last_historical_data…`, keyless `map` returns both date fields for `active` assets but none for `inactive` or
`untracked` ones. `/v3/cryptocurrency/listings/latest` sends `status.error_code` as the string `"0"`; the other
endpoints send an integer, so receipts normalise both. Whether keyed `map` returns dates for inactive assets is measured
when the key arrives (PRD §9 G0); if not, PRD §5 applies. Details: `docs/TEST-RESULTS.md`.

## Rollback

The client has no callers outside `tools/` yet. To roll back, revert the commit that added `aktuari/cmc.py`,
`aktuari/receipts.py`, `aktuari/store.py`, the tool and their tests, and remove the `api.user_agent`,
`api.keyless_max_calls_per_run`, `api.retry.stop_error_codes` and `fixtures` config keys (and their `SCHEMA` lines).
Local data under `data/` can be deleted; nothing else reads it.
