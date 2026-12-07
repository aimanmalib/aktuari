# 0036 — Asset id redirect and a designed not-found page

Status: accepted · 2026-12-08

## Context

Static asset pages exist only for some listing statuses; every other id is answered by the client page
`/aset/?id=<id>` (ADR 0015, ADR 0030). A guessed or shared link such as `/aset/1793/` therefore returned the stock
`http.server` 404 page ("Error response"), even though the site has an answer for that id. Any other mistyped address
showed the same unstyled page, with no way back into the site.

## Decision

- `aktuari layan` answers `GET`/`HEAD /aset/<digits>/` (and `/<locale>/aset/<digits>/`, with or without the trailing
  slash) that has no static page with **302** to `/aset/?id=<id>` in the same language. The id must fit
  `proof.max_id_digits`; leading zeros are dropped.
- Every other address without a file gets status **404** with the page `404/index.html` that `aktuari bina` now builds
  in each locale: the site layout, the snapshot date from the model, the search box and links to the main pages.
  It carries `noindex`, has no `hreflang` alternates and no language redirect (its twin is a real file and would answer
  200), and its language link leads to the other language's home page.
- The reply keeps `server.error_cache_control`, so a CDN does not keep a 404 for a file added later.
- The client page names the snapshot date for an id that is not in the catalogue and opens a search box under it.
- Text lives in `locales/{en,ms}.json` (`notfound.*`, `client.missing`); the page module is
  `aktuari/site/pages_notfound.py`.

## Consequences

- `/404/` itself answers 200 (it is a file); nothing links to it and search engines are told not to index it.
- A site built before this change has no `404/index.html`; the server then falls back to the stock reply.

## Rollback

Revert the commit that adds `aktuari/site/pages_notfound.py` and redeploy (`bash deploy/deploy.sh --rollback` for the
previous image). Without the page the server keeps the stock 404; without the redirect `/aset/<id>/` for an id with no
static page is 404 again.
