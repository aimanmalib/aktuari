# 0012 — Fetch and compute from the store: `aktuari ambil` and `aktuari kira`

Status: accepted · 2026-11-23

## Context

The site, server and deploy ran on a sample model (ADR 0006–0011). The daily refresh (`deploy/refresh.sh`) calls
`ambil`, `kira` and `bina` in turn; until now the first two exited 2 ("not built"), so it skipped. The API key has not
arrived yet, so the fetch is written and tested against a stand-in that answers like the API, then run for real once
the key is in `.env`. PRD K5 fixes the endpoints, K6 the definitions, K13 the refresh rule after the event (Basic plan,
info only for new or changed ids, daily credit budget).

## Decision

- `aktuari ambil` (module `aktuari/fetch.py`): `/v1/key/info` before and after (credits used today, from the reply);
  `/v1/cryptocurrency/map` for each listing status in pages of `api.map.page_size`, stopping at the first short page;
  `listings/latest`; `/v2/cryptocurrency/info` in batches of `api.info.batch_size` with `skip_invalid=true`
  (`api.info.params`). Endpoint paths live in config. Every exchange is a receipt in the store (K12).
- A `400` from `info` that names ids: those ids are dropped and listed as skipped, the rest asked again. A `400` that
  names none: the batch is split in two until the bad id is alone. Any other failure stops the run (exit 1).
- Mode comes from `refresh.basic_from` (`--mode event|basic` to force; `--mod` is the same flag). Basic asks `info`
  only for ids with no stored info or whose status or `last_historical_data` changed, newest id first, and only as many
  as `refresh.basic_daily_credit_budget` leaves after the map and listings calls; the rest wait for the next day.
- `--dry-run` (`--kering`) sends nothing and needs no key: it plans the calls from the stored snapshot and estimates
  credits with the per-endpoint rules in `api.credits` (from the API docs). Its output says "simulated"; a real run
  sums the `credit_count` CoinMarketCap returned.
- No key: `ambil` prints that nothing was fetched and exits 2, which the refresh treats as "skipped".
- `aktuari/snapshot.py` reads the store back: per status the newest complete map run (pages that follow one another
  from `start=1` and end on a short page, the way `ambil` stops). When a newer run stopped half way, the status is
  named as incomplete and `kira` refuses to compute (exit 1) rather than publish an older day as today's; `info` merged across all stored answers, newer winning, so a Basic day that refreshes some ids
  still sees the rest; rank from the newest `listings/latest`. An id under two statuses keeps the first status in
  `api.map.listing_statuses` order and is counted as a duplicate. Birth = `first_historical_data`, else info
  `date_added`, and the field used is kept per asset (K6).
- `aktuari kira` (module `aktuari/compute.py`) builds the model and the catalogue from that snapshot with
  `source.kind = "store"`, lists every receipt it read as a data receipt, checks both documents, and writes them by
  rename so `bina` never reads half a file. The fate table stays empty until the historical listings are fetched.
- A log-rank test the data cannot support (no events in any group, or a variance of zero) is left out and listed in
  the model's `tests_skipped` with the reason; a pair without a test is never a finding. Any other error the
  statistics raise on the stored data (no asset on the curve, a bad date) becomes a one-line `kira: FAIL` and exit 1.

## Not yet

- The keyless sample gave no `first_historical_data` or `last_historical_data` for any inactive or untracked asset
  (FEEDBACK.md). If a keyed call shows the same, every inactive asset counts as "no end", the curve has no events,
  `kira` finishes with all log-rank tests skipped and no findings, and the PRD fallback (inactive share by cohort,
  with its own ADR) is still to be built. The real data, not this code, decides which path the site takes.
- Assets that came back to active between two snapshots (K6) are not reported yet: it needs two real snapshots.
- The tag and chain lists are still ranked from the assets; freezing them in config follows the first real run.

## Rollback

Revert the commit that adds `aktuari/fetch.py`, `aktuari/snapshot.py` and `aktuari/compute.py`. `ambil` and `kira`
then exit 2 again and the daily refresh skips; the deployed site keeps its last build. Data already in the store stays
and is read by the next version that has these modules.
