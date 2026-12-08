# 0043 — The home page first screen holds the headline, the search and the whole card

Status: accepted · 2026-12-08

## Context

The "Coins like this one" card (ADR 0041) sits in the home page hero under the search, but the headline ran to 8
lines at 1440 x 900 and 6–7 lines on an iPhone 13, so the card started below the first screen on both. The card on
the home page also carried the full asset-page text (the rank sentence and the long note on the bars), which made
it about 600 px tall.

## Decision

1. Desktop (960 px and wider): the headline spans the full width of the hero (`.hero > h1`, `grid-column: 1 / -1`,
   `clamp(…, 4vw, 3.6rem)`), three lines in both languages at 1440 px; the text column is `6fr` beside `7fr` for the
   frames. The question, search, examples and the whole card follow in the left column, the frames on the right.
2. Phone (below 960 px): headline `min(7.6vw, …)`, at most five lines; the question, examples and card are set a
   little tighter. In the hero card the rate sits beside its sentence, and the bars and the survivorship line are
   not shown (both stay on the asset page the card title links to).
3. `likethis.card(…, compact=True)` for the home hero leaves out the rank sentence and the bar note; the asset page
   card is unchanged. Both still say "not a forecast".
4. `e2e/hero.py` measures it: headline lines (height / line height) and the bottom of the search, examples and card
   against the viewport, Chromium 1440 x 900 and WebKit iPhone 13, English and Malay (320 px: overflow only).

The h1 markup moved from inside `.hero-text` to a direct child of `.hero`; no text changed.

## Rollback

Revert `aktuari/site/static/home.css`, the `compact` argument in `aktuari/site/likethis.py` (and its use in
`home_card`), and move `<h1 id="h-title">` back inside `<div class="hero-text">` in `aktuari/site/pages_home.py`;
rebuild. `e2e/hero.py` and the test `test_home_card_is_compact_and_the_asset_page_card_is_whole` go with it.
