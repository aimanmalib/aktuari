# 0016 — Findings compare inactive shares

Status: accepted · 2026-11-23

## Context

The findings rule (PRD K9) compared the share still active 12 months after birth on two Kaplan–Meier curves, tested
with log-rank. ADR 0004 replaced the curves with the share of assets inactive on CoinMarketCap at the snapshot,
because CoinMarketCap gives no date for when an asset became inactive. On real data the curve rule found nothing
(every curve has zero deaths), and the site still described findings as "still active at 12 months".

## Decision

- The rule keeps K9's thresholds and moves them to the share (`aktuari/findings.py`, values in `config/aktuari.json`
  `findings`): two groups of the same dimension (quarter added, primary tag, chain), each with at least
  `min_n_per_group` assets, Wilson 95% intervals that do not overlap, and shares at least `min_diff_points`
  percentage points apart (the key was `min_diff_points_12m`).
- The test is the pooled two-proportion z-test, published as χ² = z² with one degree of freedom. It compares two
  shares at one date and says nothing about cause.
- Pairs are taken largest gap first, and a group already in `max_per_group` findings (1) is not used again. Without
  this, one group far from the rest (native coins, untagged assets) would fill every slot against each other group.
- If fewer than `min_count` pairs pass, the site shows those that pass and the rule; no threshold is lowered to reach
  the count. On the 2026-11-23 snapshot two pass (numbers in `docs/TEST-RESULTS.md` F1a).
- A finding page states both shares with interval and n, draws the dimension's share chart with both groups singled
  out, and links both group pages. The Kaplan–Meier site chart module, its CSS and its locale strings go; the
  survival code and its tests stay (ADR 0004).
- The model schema goes to 4; a schema 3 model is refused and `aktuari kira` writes a new one.
- The fate finding K9 also asks for waits for the fate table from `listings/historical`.

## Rollback

Revert the commit that adds this record, regenerate the fixture with `python tools/make_site_fixture.py` and run
`aktuari kira` and `aktuari bina`.
