# 0020 — Site look on the entry kit's generated tokens

Status: accepted · 2026-11-27 · amends 0006 (the "actuarial almanac" look)

## Context

0006 gave the site a paper-and-ink almanac look: Source Serif 4 for everything, hand-picked colours in `base.css`, a
text-only masthead and no dark theme switch. Side by side with other CMC hackathon entries, the site read as a page of
text: no brand mark in the header, one typeface, the real product (charts, coin pages) below the fold. The project's
design tokens (type scale, spacing, paper and ink for light and dark, one accent) are kept in one place outside this
repository and shared by every entry; the entry kit turns them into CSS variables.

## Decision

- `aktuari/site/static/token.css` is generated from the house design tokens by the entry kit, with this repository's
  identity in `brand/rupa-identiti.json` (name, accent, radius). It is never edited by hand; it is the first stylesheet
  on every page so every later sheet reads its variables.
- Accent = the amber bar of the logo (`#E8A23A`), not a red: red is already the "inactive" data colour, and two reds
  would confuse a chart reader. Amber is used for fills and underlines only, never for text on the light paper
  (2.1:1 there).
- `base.css` maps its old names to the tokens (`--paper` → `--latar`, `--ink` → `--teks`, `--rule` → `--sempadan`,
  `--ink-3` → `--teks-redup`), so page CSS is unchanged. The only colour literals left are the two data colours,
  active (green) and inactive (red), with a light and a dark value each, all ≥ 4.5:1 on their paper (a test measures
  this from `token.css`).
- Fonts: Figtree for display and body, Geist Mono through `--mono` for code and receipts; both self-hosted WOFF2 under
  the SIL Open Font License (`aktuari/site/static/fonts/LICENSE.md`). Source Serif 4 and its files are removed.
- `kit.css` (new) holds the font faces and the masthead: the logo as inline SVG with the brand file's own colours,
  the navigation, the language link and a theme switch (≥ 44 px, labels from the locales). The masthead is not sticky
  and nothing in it blurs or filters (WebKit). The tagline moves from the masthead to the home page under the title.
- Theme: follows the system until the reader presses the switch; the choice is saved in `localStorage`
  (`aktuari.tema`) and applied to `<html data-tema>` by a small inline script in the head, before first paint.

Numbers, findings, receipts, method and page behaviour are unchanged.

## Consequences

- Restyling the site is a token change and a regeneration, not a CSS rewrite.
- `NOTICE.md` still names Source Serif 4 and needs its font notice updated to Figtree and Geist Mono.
- Uppercase small-caps labels and the home page layout are untouched here; they change with the home page rework.

## Rollback

`bash deploy/deploy.sh --rollback` returns the previous image at once. To undo in the source, revert this change's
commits: the serif font files come back from git history and `base.css` regains its literal colours.
