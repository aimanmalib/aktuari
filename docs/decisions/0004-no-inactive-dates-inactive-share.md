# 0004 — No date for inactive assets: report the inactive share by cohort, not a lifetime

Status: accepted · 2026-11-23

## Context

The plan was a Kaplan–Meier table: birth = `first_historical_data`, death = an `inactive` listing status, time of
death = `last_historical_data` (definitions in `config/aktuari.json`). The first measurement with an API key
(`tools/measure_p0.py`, receipts in `docs/receipts/p0-2026-11-23.json`, numbers in `docs/TEST-RESULTS.md` G0) found:

- `map` with `aux=first_historical_data,last_historical_data`: both dates for 7,889 of 7,890 active assets, for 0 of
  1,750 inactive assets and for 1 of 29,709 untracked assets. The keys are absent, not null. The keyless sample of
  2026-11-22 showed the same.
- `info` has `date_added` for all 300 sampled ids (100 per status) but no field that says when an asset stopped.
- The key is on the Basic plan: 15,000 credits a month, and `listings/historical` refuses dates older than 12 months.

Without the time an asset stopped there is no lifetime to put on a survival curve: every inactive asset would be left
out of the curves and the curves would show no deaths at all. A curve like that is wrong, not just weak.

## Decision

Follow the project's stated fallback for this case:

- Birth for this analysis = `date_added` from `info` for every asset, so active and inactive assets are dated the same
  way (active assets also have `first_historical_data`, inactive ones do not; mixing the two would bias the cohorts).
- The headline measure becomes the **share of assets inactive on CoinMarketCap**, per birth-quarter cohort and per
  tag and chain group, with a 95 % interval, at the snapshot date. Untracked assets stay out of the share and are
  counted separately. The minimum n per group stays in config.
- Kaplan–Meier, Greenwood bands and log-rank stay in the code and their tests; they are used again only if a future
  measurement finds an end date for inactive assets.
- The method page says plainly that CoinMarketCap gives no date for when an asset became inactive, so this is a share
  at one date, not a lifetime. Test-results targets that assumed curves are restated with the reason.
- The fate table (what happened to the top assets of a past listing) uses `listings/historical` within the 12 months
  the Basic plan allows, unless the key is upgraded during the event; it is not a headline finding while it covers one
  year.
- The deploy with the key waits until the share is built: the daily refresh would otherwise publish curves with no
  deaths.

## Rollback

If a later measurement (another plan, another field) gives an end date for inactive assets, set the definitions back
to `last_historical_data` in config, restore the curve pages as the headline and mark this record superseded. The
share pages can stay as a second view.
