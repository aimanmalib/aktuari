# 0032 — Live-call floor measured for the judging weeks

Status: accepted · 2026-12-07

Supersedes: 0027

## Context

ADR 0027 set the live-call floor (`proof.shutdown_below_monthly_credits`) to 7,000 remaining credits and kept the Basic
refresh budget at 300 credits a day. Both numbers rested on an estimate of 3,575 credits used in December at close.
Measured on 2026-12-07 at 15:12 UTC (`/v1/key/info`, 0 credits, receipt `cdf7b562ab9b`), the month had already used
9,856 credits: the monthly ranking calls behind the life table (ADR 0028) came after ADR 0027.

Three event refreshes are left before close (19:00 UTC on 7, 8 and 9 December, 396–397 credits each, from the
receipts). With about 150 live calls on top, December use at close is about 11,200. If the event's use counts against
the Basic month of 15,000 credits, 3,800 are left when the key returns to Basic. A floor of 7,000 would have refused
every live call for the whole judging period (10–25 December), and 22 refreshes at 300 credits (6,600) would not fit
either.

A Basic refresh spends its whole budget every day. The dry run plans from the stored snapshot compared with itself, so
it reports no info ids wanted. The stored `map` bodies show otherwise: from one daily refresh to the next, 7,765–7,895
ids are new or have a changed status or `last_historical_data` (13 day pairs, 24 Nov – 6 Dec), far more than any daily
budget allows. New ids are 0–31 a day, and the refresh asks for the highest ids first, so new ids come first.

## Decision

- `refresh.basic_daily_credit_budget` goes from 300 to 25: about 1 credit for `listings/latest` (the `map` pages
  answered with 0 credits in every stored receipt) and 15 info batches, 1,500 ids a day, enough for every new id.
- `proof.shutdown_below_monthly_credits` goes from 7,000 to 1,000. `aktuari.proof.basic_refresh_need` computes what
  it must cover from the config: refreshes from `refresh.basic_from` to the monthly reset, rounded up to 23 days, at 25
  credits (575), plus what the live call can spend between two `/v1/key/info` checks (6 a minute for 3,600 seconds,
  360). Need 935; floor 1,000.
- Two config values record the month: `proof.basic_monthly_credits` (15,000) and `proof.month_used_at_basic` (11,200,
  the measurement above). The live call then has 2,800 credits on the first day of Basic, about 470 hours at the
  global limit of 6 a minute, and each answer is cached for 15 minutes.
- A test reads the floor from the config, checks it covers the need and stays below the credits left at Basic, and
  shows the previous values (300 and 7,000) failing both checks. `tools/measure_floor.py` repeats the measurement.

## Rollback

Set `proof.shutdown_below_monthly_credits` back to 7000 and `refresh.basic_daily_credit_budget` back to 300 in
`config/aktuari.json`, and delete the `proof.basic_monthly_credits` and `proof.month_used_at_basic` lines with their
checks in `aktuari/config.py` and `tests/test_proof_floor.py`. Redeploy with `deploy/deploy.sh`, or roll the image back
with `deploy/deploy.sh --rollback`. If December use at close turns out higher than 11,200, raise
`proof.month_used_at_basic` and, if the test then fails, lower the floor no further than the need it prints.
