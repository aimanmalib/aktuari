# 0007 — Groups, the findings rule, the top-100 fate table and CSV downloads

Status: accepted · 2026-11-22

## Context

PRD S3 and S4 ask for survival curves by birth quarter, primary tag and chain, a log-rank test between groups,
3–5 findings chosen by a fixed rule (K9), a "fate of the top 100" table (K8) and CSV downloads of derived statistics
only (K18). Pages: `/kohort/<key>`, `/nasib`, `/dapatan/<id>`, `/maklum-balas`. The real catalogue and the historical
rankings need the API key, so everything must also build from the synthetic fixture (ADR 0006).

## Decision

- **Three dimensions, one key per asset each** (`aktuari/cohorts.py`): `quarter` (`2021-q3`, from the first data
  point), `tag` (first ranked tag the asset carries, else `no-tag`), `chain` (`native` for coins without a platform, one
  of the ranked platforms, else `other`). Keys are lowercase and URL-safe; a page path is `kohort/<dimension>-<key>/`.
- **Tag and chain lists come from config once frozen.** Until `groups.tags.frozen` / `groups.chains.frozen` are set
  (K1, before G1), the lists are ranked from the assets with the K7 rule: top N tags among assets born on or after the
  cutoff, skipping the portfolio and launch patterns; top N platforms.
- **Minimum size decides drawing, not listing** (`aktuari/groups.py`). Every group keeps its counts and its page; a
  group under `definitions.min_n_per_curve` gets `curve: null`, is not drawn, is not exported, and is left out of the
  log-rank test across its dimension. Drawn groups also get a two-group log-rank test against the rest of their
  dimension.
- **The findings rule is code, applied after the computation** (`aktuari/findings.py`): pairs within a dimension, both
  drawn, each at least `findings.min_n_per_group` assets, 95% intervals at 12 months that do not overlap, a gap of at
  least `findings.min_diff_points_12m` points. Largest gap first, at most `findings.max_count`; `findings.order` can
  fix the order by id. Each finding stores both groups' n, share, interval, the gap and a pairwise log-rank test. The
  page states numbers and definitions only; optional prose lives in `kandungan/<lang>/findings/<id>.md`. The fate
  finding K9 asks for is added with the historical rankings (F1).
- **Fate table** (`aktuari/fate.py`): one row per historical snapshot, counting today's status of that day's top N
  (`active`, `inactive`, `untracked`, `unknown` when the id is missing from today's map) and how many are still in the
  top N. Drawn as stacked bars (active, inactive, grey for the rest) at build time.
- **CSV = derived statistics only** (`aktuari/site/downloads.py`): `data/curves.csv` (life table rows of the overall
  curve and every drawn group) and `data/fate.csv`. No id, name, symbol or slug column.
- **Thinned chart points.** Charts and the reading line keep the first point and the last point in each plot column.
  The survival curve only falls, so nothing visible changes, and a page with a catalogue of tens of thousands of
  assets stays small (fixture home page 393 KB → 96 KB). Life tables and findings use the exact model values.
- **Model schema 2** adds `groups`, `findings` and `fate`; `model.check` refuses a schema 1 document.
- **`/maklum-balas`** renders `FEEDBACK.md` (English; marked `lang="en"` on the Malay page) and says it is pending while
  the file does not exist.

## Consequences

- The fixture now has 5,000 synthetic assets with neutral group names (`sample-tag-a`, `sample-chain-1`) so that
  drawn and undrawn groups and at least one finding are exercised; its model file is about 400 KB.
- One page per group means about 50 quarter pages; each is small, and an undrawn page only lists counts.
- K1 must write the ranked tag and chain lists into config and set `frozen` so groups stop moving between snapshots.
- Pages with a slug are built once per group or finding (`pages.instances`). Paths and the page context moved to
  `aktuari/site/context.py`; page bodies live in `pages.py`, `pages_groups.py` and `pages_fate.py` (this updates the
  "add a function to `pages.py`" note in ADR 0006).

## Rollback

Revert the commit that adds `aktuari/cohorts.py`, `groups.py`, `findings.py`, `fate.py` and the `pages_groups`,
`pages_fate`, `bars`, `downloads` site modules; regenerate the fixture with `python tools/make_site_fixture.py`. The
schema 1 model and the W1 pages build again unchanged.
