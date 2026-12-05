# 0027 — Live demo on the Basic plan after close

Status: accepted · 2026-12-05

## Context

Event API access ends when submissions close (2026-12-09T23:59Z) and the key reverts to the free Basic plan,
15,000 credits a month. Judging runs 10–25 December and results come on 30 December, so the site must keep its
daily refresh and its live call on Basic for three weeks.

Measured from the receipts, December use at close will be about 3,575 credits. 22 Basic refreshes (10–31 December)
at `refresh.basic_daily_credit_budget` 300 can need up to 6,600. The live call (`/api/bukti`) stopped only below
2,000 remaining credits, so visitors could spend the month down far enough to stop the refresh. Its last answers
lived in memory, so after the daily container restart a refused call was an error page rather than a cached answer.

## Decision

- `refresh.basic_daily_credit_budget` stays 300: the December ceiling is 10,175 of 15,000.
- `proof.shutdown_below_monthly_credits` goes from 2,000 to 7,000, above the 6,600 the Basic refreshes can need.
- When a limit, the floor or a CoinMarketCap error stops a live call and the id has no answer in memory, the server
  reads the newest successful receipt for that id from the live-call store (`Store.latest_answer`), checks the body
  against its SHA-256 and answers `source: cached` with the reason and the age from the receipt's fetch time.
  A missing or altered body is not shown.
- The asset page states in one sentence whether the reply is live (HTTP status, credits) or cached (age, reason).
  The words are in the locale files (`asset.proof_live`, `asset.proof_cached`, `asset.proof_reason_*`).
- `refresh.uptime_monitor_until` moves from 2026-12-25 to 2026-12-30T23:59:00Z, the day of the results.

## Rollback

Set `proof.shutdown_below_monthly_credits` back to 2000 and `refresh.uptime_monitor_until` back to
2026-12-25T23:59:00Z in `config/aktuari.json`. The store fallback is one call in `Proof._refused`
(`self._stored(asset_id)`); removing it restores the memory-only cache. Redeploy with `deploy/deploy.sh`, or roll the
image back with `deploy/deploy.sh --rollback`.
