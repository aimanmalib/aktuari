# 0022 — robots.txt for link previews, and pictures retaken from the new look

Status: accepted · 2026-11-28 · builds on 0021 (home page shows the product)

## Context

The live `robots.txt` held only the comment block the CDN adds and no group of our own, so whether a chat app's
preview bot may fetch the page depended on defaults. The frame screenshots, the link-preview image and the README
screenshots were taken before 0020 and 0021 and showed the old look (capitalised labels, serif type).

## Decision

- **robots.txt:** the build writes `robots.txt` at the site root from `site.preview_bots` in `config/aktuari.json`:
  one group naming every link-preview bot with `Allow: /`, then `User-agent: *` with `Allow: /`. If the site is ever
  closed to crawlers with a `Disallow` under `*`, the preview group stays and shared links keep their card. The config
  check refuses an empty list and any token with a space, `:` or `#`, which would break the file.
- **Pictures:** `e2e/frames.py` retakes the frame shots from the live site; `tools/social_assets.py` now also writes
  the README screenshots (`social.readme_shots`: Chromium 1440×900 and WebKit iPhone 13, light theme, first screen)
  next to the preview image, so every committed picture of the site comes from one of two scripts. The preview image
  has a size cap, `social.image_max_kb`, checked by the tests.
- The `og:image` and `twitter:image` URLs carry `?v=<hash of the image>`, like the stylesheets: the CDN keeps images
  for hours and chat apps keep previews longer, so a new image needs a new URL.
- Order: frames first, deploy, then the preview image and README shots from the deployed page, so the frames inside
  them are the new ones.

## Rollback

Revert the commit and run `deploy/deploy.sh --rollback`. Without the file the CDN serves its own comment block again;
the old pictures come back with the revert.
