# 0018 — Full history on the Startup plan, and one fate finding

Status: accepted · 2026-11-27 · amends 0017

## Context

ADR 0017 limited `listings/historical` to the Basic plan's 12 months and kept the fate table out of the findings
(PRD section 5). The key has since moved to the Startup plan: every `/v1/key/info` answer from 2026-11-24 19:00 UTC on (first: receipt `7faffc33bfa3`) reports
`credit_limit_monthly` 450,000 (the Basic answers reported 15,000). On 2026-11-27 `ambil --history-only` asked for the
24 PRD K5.3 dates the window had left out, 2014-01-01 to 2025-07-01: all 24 came back HTTP 200, 24 credits, 0
refused. The table now has 36 dates from 2014-01-01.

PRD K9 asks for "one fate-table finding" beside the share findings, chosen after the computation by a rule.

## Decision

- `api.listings_historical.plan_history_months` = `null` in config: no window. Stored dates are never fetched
  again (ADR 0017), so the daily run keeps spending one credit a month on history, also after the move to the
  Basic refresh mode on `refresh.basic_from` (PRD K13: K5.3 is not repeated).
- The fate finding (`aktuari.fate.finding`, model `fate_finding`, schema 5) is the oldest fate row with at least
  `findings.fate_min_n` (100) ranked assets, so the list it follows is a full top 100; on 2014-01-01 CoinMarketCap
  ranked 69 assets. There is no finding while the table is cut to a plan window (PRD section 5).
- Its statement is the row's counts only: how many of that day's top 100 are active, inactive on CoinMarketCap,
  untracked or not listed today, and how many are still in the top 100. No interval: the row counts the whole
  list, it is not a sample.
- It is listed as a card after the share findings (home and `/dapatan/`) and links to its row on `/nasib/`, which
  is shaded and has the anchor `#fate-finding`; the row's date links to its `listings/historical` receipt.
- `tools/recompute.py` counts the row again from the raw `listings/historical` body, today's map statuses and the
  latest `listings/latest` ranks, and checks that its date is the oldest full list (PRD H7).

## Rollback

Set `plan_history_months` back to 12 (the stored older dates are then no longer asked for; they stay in the store and
the fate table keeps showing them), or revert the commit that adds this record and regenerate the site fixture with
`python tools/make_site_fixture.py`. Run `aktuari kira` and `aktuari bina`; a model written by this code has schema 5
and the older builder refuses it until `kira` runs again.
