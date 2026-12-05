# 0026 — Numbered headline and a lighter receipts page

Status: accepted · 2026-12-05

## Context

The home page heading was a label ("Share of listed coins now inactive on CoinMarketCap"), with the numbers in the
paragraph below it. Since ADR 0025 the census gives one number that does not depend on which non-active label an asset
carries: how many listed assets are active today. The "Check it in 60 seconds" list stopped at the receipts page,
although every asset page can ask CoinMarketCap again live (`/api/bukti`).

The receipts page listed every stored call. With a full fetch of the catalogue (5,173 calls on the 5 December
snapshot, 5,126 of them `/v2/cryptocurrency/info`) the page was 7.2 MB of HTML (1.7 MB compressed) before a reader
opened a single fold.

## Decision

- The home page `<h1>` is the census count, from `model["census"]`: "{active} of the {total} assets CoinMarketCap
  lists are active today" (`home.title` in each locale). Both numbers link to the receipts like every published
  number (PRD H6). The document title uses the same sentence without links. The paragraph below gives the rest of the
  census (inactive, untracked) and the scoped inactive share, unchanged (K6).
- "Check it in 60 seconds" gains a fifth step: the live CoinMarketCap call on the asset page of
  `site.live_proof_asset`. The step is left out, and the count in the intro follows, when that page is not built
  (the sample build).
- The receipts page lists, per endpoint, the newest `receipts.rows_per_endpoint` calls (config), plus every call
  another page links to by its row id (the snapshot behind each fate row). The fold label says how many of how many
  are shown. The endpoint summary table still counts every call.
- Every call is in `/data/receipts.csv` (time, endpoint, parameters, HTTP status, credits, access mode, SHA-256,
  used). This is call metadata only, never a response body (PRD K18); the key is never stored, so it cannot appear.

## Result

Measured on the live site; see "Receipts page weight" in `docs/TEST-RESULTS.md`.

## Rollback

Revert the commit and rebuild the site (`python -m aktuari bina`); the model is unchanged, so no recompute is
needed. `deploy/deploy.sh --rollback` returns to the previous image. Setting `receipts.rows_per_endpoint` to a number
above the largest endpoint's call count lists every call again without a code change.
