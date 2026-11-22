# 0009 — One server for the site and the live proof

Status: accepted · 2026-11-22

## Context

PRD K4 asks for one `python:3.12-slim` container running `aktuari layan`: the built site plus `/api/bukti/<id>`. PRD
K11 says that route calls `GET /v2/cryptocurrency/info?id=<id>` with the server's key, caches each id for 15 minutes,
allows 6 calls a minute overall and 2 a minute per visitor, answers with the request as a `curl` line that names
`$CMC_API_KEY`, the HTTP status, `credit_count`, the time and an excerpt of fields, and falls back to the last answer
labelled "cached" when a limit or the credits stop a call. PRD §6 adds a shutdown below 2,000 monthly credits. The site
sits behind Cloudflare (orange) and Traefik, so the address that connects to the container is Traefik's.

## Decision

- **Standard library only**: `http.server.ThreadingHTTPServer` with a `SimpleHTTPRequestHandler` subclass
  (`aktuari/server.py`). No directory listings. Every reply has `X-Content-Type-Options`, `Referrer-Policy`,
  `X-Frame-Options`, and a `Cache-Control` from config (`server.html_cache_control`, `server.asset_cache_control`,
  `server.api_cache_control`), all with `no-transform`, so Cloudflare does not rewrite HTML or inject its beacon.
  Traefik does the compression.
- **Visitor address** (`aktuari/clientip.py`): `X-Forwarded-For` is never read. `X-Real-Ip` is trusted only when the
  TCP peer is in `proof.proxy_ranges` (Traefik overwrites it); `CF-Connecting-IP` is trusted only when that hop is in
  `proof.cloudflare_ranges`. IPv6 visitors share one bucket per /64.
- **Proof logic** (`aktuari/proof.py`), all numbers from `proof.*` in config:
  - ids are 1 to `proof.max_id_digits` digits; anything else is a 404 and never reaches the API;
  - a cached answer younger than `proof.cache_seconds` is returned without a call, labelled
    `"source": "cached", "reason": "fresh_cache"` with its age;
  - limits count calls actually sent, not page views; refused calls return the last answer for that id with the
    reason (`rate_limit_ip`, `rate_limit_global`, `credit_floor`, `no_key`, `cmc_error`), or an error document with the
    same reason and HTTP 429, 502 or 503 (with `Retry-After` for rate limits) when nothing is cached;
  - remaining credits come from `proof.key_info_endpoint`, checked at most every `proof.key_info_seconds`; below
    `proof.shutdown_below_monthly_credits` no call is sent. If that check fails, the value stays unknown and only the
    per-minute limits bound spending (they cap the worst case at 6 calls a minute);
  - `proof.max_attempts` is 1, so a visitor never waits through the batch client's back-off;
  - a fresh client per call, writing its receipt to a separate store (`paths.proof_database`, `paths.proof_raw_dir`),
    so proof calls never mix with the fetch receipts the statistics are built from;
  - the cache is bounded by `proof.cache_max_entries` (oldest dropped first) and lives in memory.
- **No key, no calls**: without `CMC_API_KEY` the server still serves the site and the proof route answers `no_key`.

## Consequences

- The cache is lost on restart; the first visitor after a deploy pays one call. Acceptable at 6 calls a minute.
- The Cloudflare address list is in config and must be updated by hand if Cloudflare publishes new ranges.

## Rollback

`aktuari layan` is additive: to drop the live proof, stop routing `/api/bukti/` (the asset page shows "not available"
and the static site keeps working from any static file server). To revert the server entirely, check out the commit
before this ADR; the build output and the site do not depend on it.
