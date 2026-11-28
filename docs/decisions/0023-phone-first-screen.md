# 0023 — Phones open on the headline and the product

Status: accepted · 2026-11-28 · builds on 0021 (home page shows the product)

## Context

A side-by-side review of the home page against other entries in the same category, on a WebKit iPhone 13 and at
320 px, found the weakest point was the phone. The navigation wrapped into a second block, and the device frames sat
below the lede, the search box and both buttons, so the first screen on a phone was text only. On desktop the frames
were already on the first screen.

## Decision

- Below 760 px the navigation is one row that scrolls sideways inside itself, fading at the right edge so the cut-off
  link reads as "more". The page itself does not scroll sideways. Links keep their 44 px touch height.
- Below the two-column width (960 px) the opening reads headline, tagline, frames, then lede, search and buttons.
  This is done in CSS order only (the text block becomes `display: contents` in that range). The HTML order, and so
  the reading order for screen readers and the desktop layout, is unchanged.
- `e2e/flows.py` checks this at every tested width: the navigation links share one row and the frames start inside
  the first viewport. The check fails on the previous phone layout.

## Rollback

Revert the commit and run `deploy/deploy.sh --rollback`. The phone layout returns to the wrapped navigation and the
frames below the buttons.
