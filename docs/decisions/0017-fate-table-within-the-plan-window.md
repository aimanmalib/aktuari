# 0017 — Fate table within the plan's history window

Status: accepted · 2026-11-23

## Context

The fate table (PRD K8) counts, for each historical top 100, where those assets stand in today's catalogue. PRD K5.3
asks `listings/historical` for 1 January and 1 July of every year from 2014. The key is on the Basic plan, which
answers dates from the last 12 months only: `date=2014-01-01` came back as HTTP 400 "Your plan allows 12 months of
historical access" (receipt `cc6292076908`, FEEDBACK.md). Inside that window K5.3 gives two dates (2026-01-01 and
2026-07-01). PRD §5 says that on the Basic plan the fate table covers one year and is not a headline finding.

## Decision

- Snapshot dates = K5.3's `month_days` of every year `first_year`..`last_year`, plus the first day of each of the last
  `recent_months` (12) months, all before today (`aktuari/history.py`, values in `config/aktuari.json`
  `api.listings_historical`). The monthly dates give the one-year table twelve rows instead of two.
- Dates older than `plan_history_months` (12) are not asked for. `null` lifts the limit (a plan with full history);
  the older dates are then fetched on the next run.
- A stored HTTP 200 answer for a date is never fetched again: a past ranking does not change. The daily refresh
  therefore spends one credit a month on history (`limit=100`, 1 credit per 100 rows). A date refused with HTTP 400
  is kept as a receipt and skipped; the rest of the run goes on.
- `aktuari ambil --history-only` fetches only the missing dates between two `/v1/key/info` calls, for the first
  fetch and after a plan change, without a full refresh.
- Rows are ordered by `cmc_rank`. Each fate row keeps the sha256 of its `listings/historical` receipt; on `/nasib/`
  the row's date links to that call on the receipts page (PRD H6). When `plan_history_months` is set, the page says
  the plan answers that many months only and where the table starts.
- No fate finding is published while the window is one year (PRD §5).

## Rollback

Revert the commit that adds this record and regenerate the fixture with `python tools/make_site_fixture.py`. Stored
`listings/historical` receipts are harmless to the older code: it does not read them. Run `aktuari kira` and
`aktuari bina`.
