# 0050 — List check bars on an absolute scale

Status: accepted · 2026-12-09

Supersedes: ADR 0048, only the bar scale in Decision 1
Menindih: aktuari#ADR-0048

## Context

The list check `/semak/` (ADR 0048) drew each rate bar relative to the highest rate in the list. With TRUMP (9.6 %),
PEPE (1.0 %) and BTC in one list, TRUMP's bar filled the whole track, so a 9.6 % rate looked like a certain exit,
and the same coin drew a different length in a different list. The printed value was right; the bar told another
story.

## Decision

1. The bar width is the rate itself on a 0–100 % track: a 9.6 % rate fills 9.6 % of the track in every list. One
   function, `barWidth` in `aktuari/site/static/portfolio.js` (between the `portfolio-bar:begin/end` markers), clamps
   the width to 100 % and keeps a 1.5 % sliver for small non-zero rates so the bar stays visible next to its value.
2. Everything else in ADR 0048 is unchanged: matching, order, wording, the "No rate" reasons and the printed value.
3. `tests/test_portfolio.py` `test_bar_width_is_absolute` runs `barWidth` under Node.

## Rollback

Restore `rateCell(row, top)` with `Math.max((parseFloat(row[8]) / top) * 100, 1.5)` and the `top` (highest rate in
the list) in `show` of `portfolio.js`, delete `barWidth` and its test, then rebuild.
