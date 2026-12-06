# 0028 — Monthly rankings since 2013 at full depth

Status: accepted · 2026-12-06

## Context

The top-100 fate table (ADR 0017, 0018) reads `listings/historical` with `limit` 100 on two dates a year. It says
what became of the largest assets, not how long an ordinary asset stays in the ranking. CoinMarketCap answers the
same endpoint with up to 5,000 rows per call and a `start` offset, back to 2013, on the event's Startup plan. After
close the key returns to Basic, which answers 12 months of history only, so this data can only be fetched before
2026-12-09T23:59Z. ADR 0004 left out a lifetime because the API gives no date an asset became inactive; a monthly
ranking gives a different, observable lifetime: the months an asset was in CoinMarketCap's ranking.

## Decision

- New config block `api.rankings`: the first day of every month from 2013-05-01 to 2026-12-01 (164 dates),
  `limit` 5,000, `paginate` true, at most `max_pages_per_date` pages per date, `credit_cap` 15,000.
- One check before the run, `date=2022-01-01&limit=5000&start=5001`, answered 3,642 rows, so `start` pages exist:
  each date is fetched in pages of 5,000 until its last page. A page is the last only when it is empty, or short
  and its highest `cmc_rank` is below the last rank it was asked for (`start + 4,999`). A short page alone does not
  end a date: CMC answered four first pages with 4,998 or 4,999 rows whose highest rank was 5,000, and each had a
  second page of 3,816 to 4,846 rows. The coverage is every row CMC serves for the date, not only its top 5,000.
- The calls go one at a time (`api.keyed_min_interval_seconds`), each with a receipt, into a store of their own
  (`paths.rankings_database`, `paths.rankings_raw_dir`). The fate table and the receipts the site lists today do not
  read them, so the live pages do not change until a page uses this data and says so.
- A run stops before a call whose largest possible cost (`limit` / `api.credits.historical_per_credit`) would take
  the credits reported by the stored rankings receipts past `credit_cap`. A page with a stored HTTP 200 answer is
  never asked for again, so a stopped or failed run resumes where it ended. `/v1/key/info` is read before and after.
- One `GET /v2/cryptocurrency/info?symbol=BTC` call is stored with the rankings: it shows how many listed assets
  answer to one symbol, for FEEDBACK.md.
- Command: `python -m aktuari ambil --rankings` (`--dry-run` plans without sending; `--probe` sends the check only).
- Raw bodies stay on the host under `data/` and are not published; only statistics derived from them are.

## Rollback

Remove `api.rankings` and the two `paths.rankings_*` keys from `config/aktuari.json`, their entries in
`aktuari/config.py`, the `--rankings`/`--probe` options in `aktuari/cli.py`, `aktuari/rankings.py` and
`tests/test_rankings.py`. Nothing on the site reads this store yet, so no page changes. The fetched receipts and raw
bodies stay on the host; they cannot be fetched again on the Basic plan after close.
