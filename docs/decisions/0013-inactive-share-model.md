# 0013 — The inactive share in the model, and frozen groups

Status: accepted · 2026-11-23

## Context

ADR 0004 moved the headline from a lifetime curve to the share of assets inactive on CoinMarketCap, by group, at the
snapshot date. The model (`aktuari/model.py`) only held curves, and the tag and chain groups (PRD K7) were ranked
afresh from every snapshot, so a group could appear or vanish between two daily refreshes.

## Decision

- `aktuari/share.py` builds a `share` section in the model (schema 3): overall and per birth quarter, primary tag and
  chain, each with `n`, `inactive`, `share` and a 95 % interval (`definitions.confidence_level`).
- Birth for the share is `share.birth_field` (`date_added`), read from the `map` row when present, else from `info`,
  and kept on each asset as `added`. Assets without it are counted per status in `no_birth`; statuses in
  `share.excluded_statuses` (untracked) are counted in `excluded`. Neither enters a share.
- The interval is the Wilson score interval. It stays inside 0..1 and keeps its coverage for shares near 0 or 1 and
  for small groups, where the normal approximation does not. It is a few lines of the standard library; the test
  checks it against the published 5-of-10 values.
- A group under `share.min_n_per_group` keeps its counts and gets no share or interval, so the site cannot print a
  share it cannot support.
- Tags are ranked by the share's birth date, which every status has (inactive assets have no
  `first_historical_data`). Untracked assets do not rank tags or chains: they stay out of every share, and the first
  keyed snapshot showed two tags carried almost only by them. The model and the asset catalogue use the same ranking.
- `tools/freeze_groups.py` ranks the tag and chain lists once from the first full keyed snapshot and writes them to
  `config/aktuari.json` with `frozen: true`. From then on every refresh compares the same groups. It edits only those
  lines and refuses a config that is already frozen.
- The curves stay in the model as before (ADR 0004); the site switches to the share in a separate change.

## Rollback

Revert the commit that adds `aktuari/share.py`: the model goes back to schema 2 and the fixture is regenerated with
`python tools/make_site_fixture.py`. To unfreeze the groups, set `frozen` to `false` and `list` to `[]` for both
groups in config; the next `aktuari kira` ranks them again.
