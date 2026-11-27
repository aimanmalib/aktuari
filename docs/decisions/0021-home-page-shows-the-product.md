# 0021 — Home page shows the product

Status: accepted · 2026-11-27 · builds on 0020 (site look on the entry kit's tokens)

## Context

After 0020 the whole site shared one look, but the home page was still a headline, a paragraph and a chart below the
fold. A visitor saw no Aktuari pages until they clicked, and the page had four sections. The entry kit's direction
asks for the real product in a phone and a browser frame on the first screen, a short story below it (proof, how to
check, questions, demo) and no new facts.

## Decision

- **Opening:** headline, tagline and lede as before, the search box, one filled action (search) and one outlined
  action (method). Beside it a CSS browser frame and phone frame, each holding a real screenshot of the site: a chain
  page in the browser, an asset page in the phone. Light and dark shots; CSS shows the one that matches the theme and
  the dark one is lazy-loaded so a light page never fetches it. Width and height come from the WebP header, so the
  frames reserve their space before the images arrive.
- **Shots:** `e2e/frames.py` takes them from the live site (WebKit iPhone 13 for the phone, Chromium 1440×900 for the
  browser) and writes WebP no larger than `site.shots.max_kb`. Pages, device, viewport and sizes are in
  `config/aktuari.json` `site.shots`.
- **Census:** under the opening, 100 squares, one per percent of the active and inactive assets; the inactive ones
  (the headline share, rounded) are scattered and fill in once on load. It restates the headline and adds no number.
- **Sections:** the quarter chart, the latest snapshot, findings, the 60-second check, questions, demo: six `h2`
  sections. The latest snapshot prints the counts by status as built (each a link to the receipts) and re-reads
  `data/summary.json`, which the build now writes, so a cached copy of the page still shows the newest counts. States
  loading / read / empty / failed; `?keadaan=` forces one for browser checks. The page makes no CoinMarketCap call.
- **Questions** answer only from facts already in the README and the method; the ids are `site.faq`, the text is in
  the locales, and the thresholds in the answers are read from config. The demo lists `site.demo_commands`; a video
  appears only when `site.video_url` is set.
- **Labels:** small-caps labels and table headers become normal case at weight 600, and the finding cards lose their
  Roman numerals: the findings are not a sequence. The 60-second check keeps its step numbers because it is one.
- Motion: the frames rise once and the inactive squares fill in once; both stop under `prefers-reduced-motion`. No
  blur, no backdrop filter.

## Consequences

- The home page is longer (six sections instead of four) and carries about 60 KB of images in one theme.
- When a page shown in a frame changes look, the shots must be taken again (`e2e/frames.py`); the numbers in them are
  whatever the live site showed at that time.
- `e2e/shots.py` runs a home journey in each language: two frames with a loaded shot, every question opened after
  scrolling without horizontal overflow, and the empty and failed snapshot states.

## Rollback

`deploy/deploy.sh --rollback` restores the previous image; reverting this commit restores the old home page (the
`pages.py` home function, no `home.css`/`bands.css`, no `summary.json`). The shots and config keys can stay unused.
