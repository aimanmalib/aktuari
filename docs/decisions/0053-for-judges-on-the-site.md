# 0053 — "For judges" on the site, not only in the README

Status: accepted · 2026-12-09

## Context

The README has a "For judges: check it in 60 seconds" section, but the live home page only had a "Check it in 60
seconds" list with the demo video and five steps on the site. A judge who opens the site first could not reach the
slide deck, the description of how it is built, or the way to run the tests without going to the repository and
looking for them.

## Decision

1. The home page's check section gets `id="for-judges"` and the title "For judges: check it in 60 seconds" (EN) /
   "Untuk juri: semak dalam 60 saat" (MS), the same words as the README heading.
2. Under its intro, one row of three links that leave the site: the slide deck (`docs/deck.pdf` on GitHub), "how it is
   built" (the README section) and "run the tests yourself" (the README "Run it" section). Each carries the drawn
   external mark and a new-tab note for screen readers, like the video step.
3. The links are a list in config `site.for_judges` (`key` = locale text under `home.`, `url`); only `https://` URLs
   are drawn, and an empty list draws no row. Text is in `locales/en.json` and `locales/ms.json`.
4. The README section links the deck, "How it is built", `make check` and `demo/run.sh --check`.

No number on any page changes; no API call.

## Rollback

Set `site.for_judges` to `[]` in `config/aktuari.json` to remove the row, or revert the release commit: the
`id="for-judges"`, the title text, the two CSS selectors `.links .ext` / `.links .vh` in `bands.css` and the tests in
`tests/test_site_home.py` go back together.
