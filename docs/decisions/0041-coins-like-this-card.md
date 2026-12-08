# 0041 — "Coins like this one" card first on asset pages, in the home hero and in search

Status: accepted · 2026-12-08

## Context

An asset page printed two leaving rates in its rank section: the share of assets ranked as long that left the
ranking within 12 months (age only, ADR 0034) and, one line below, the share for its rank band and age (ADR 0039).
For Pepe that is 27% and 1.0%, with nothing saying which one applies. Both sat under the year-added strip and the
life line, so the per-asset answer was not on the first screen. The home page showed screenshots and an example
list, but no answer for one coin, and search results gave no rate at all.

## Decision

1. **Card** (`aktuari/site/likethis.py`, `id="coins-like-this"`): the asset's cell of the rank-band table
   (`aktuari.rank_hazard`, no second computation): the rate in large type, the sentence with how many different
   assets the cell holds and its 95% interval, and three bars on one scale: its own cell; the top 100 at the same
   age (for a top 100 asset, the lowest band at the same age instead); and any rank ranked at least as long (the
   age-only chance, printed as the rank section prints it). The note: "A base rate from past rankings, not a
   forecast." plus one sentence that the first bar is the one that applies and why the rank section differs.
2. **No rate**: never ranked since the first monthly ranking, not in the latest ranking (with its last rank), ranked
   already in the first ranking (age unknown), or fewer than `rank_hazard.min_assets` assets in the cell. The card
   says which, and adds the year-added line from the census.
3. **Placement**: first block after the title on static asset pages and on the client page (`asset-client.js`
   fills the same card from the `bands`, `rank` and `like` client data); the year strip moves below the rank
   section. The rank-band sentence moves from the rank section into the card (one place, no duplicate).
4. **Home hero**: the card of `home.example_id` (config; Pepe, 24478) under the search examples, titled with the
   asset's linked name. The device-frame screenshots stay; on phones the card comes before them.
5. **Search**: index rows of assets ranked in the latest month gain a third rank field, the card's rate (or ""),
   shown in the result line ("1.0% left within 12 months at this rank and age").
6. Texts in `locales/{en,ms}.json` (`like.*`, `search.rate`); no safe/risky or buy/sell wording (tested).

## Considered

- Replacing the hero screenshots with the card: rejected, the frames show the real product on a phone and a
  browser, which the home page is built around; the card goes next to them instead.
- A separate per-asset model: rejected, the rank-band table already has the walk-forward test (ADR 0038).

## Rollback

Revert the 1.1.33 release commit: `likethis.py`, `tests/test_likethis.py` and `e2e/likethis.py` go; the
rank-band sentence returns to the rank section (`rankchart.section`, `<p class="rank-band">`) and to
`asset-client.js` `bandLine`; the year strip leads asset pages again; `search_index._rank_now` returns two fields;
remove `like.*`, `search.rate` and `home.example_id`. Rebuild the live site with the usual deploy.
