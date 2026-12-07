# 0033 — Plain words and the search on the first screen

Status: accepted · 2026-12-07

## Context

The home page opened with the life-table headline, then the tagline, the census lede and only then the search field.
Measured on the live site on 2026-12-07 (Chromium 1440×900, WebKit iPhone 13 at 390×664): the bottom of the search
field sat at 971 px on the desktop and at 1,020 px (English) and 1,133 px (Malay) on the phone, below the first
screen in every case. Nothing on the first screen said who the page is for or what question it answers.

The home and asset pages also used the project's own terms without saying what they mean: "inactive share",
"untracked, not counted", "left out of every share", "95% CI", and the home finding cards printed the χ² statistic.
The two strongest results of the life table (ADR 0031) were only on its own page.

## Decision

- The search field moves straight under the headline. Its label is a sentence that names the reader and the question
  (`home.question`): someone about to buy a coin, and how long coins like it stayed in the ranking. Below 960 px the
  headline and the search come first, then the device frames, then the tagline and lede.
- Two findings in plain sentences sit over the life-table chart on the home page (`pages_lifetable.home_points`):
  two entry years compared at one age, and how many of the once-ranked assets that are not active today a query for
  inactive assets finds. The years and the age are in `life_table.home_points`; every number comes from the life
  table and links to the ranking calls on the receipts page. The sentence says "faster" or "slower" from the numbers.
- The chart draws those two entry years in full ink, thicker, with the year at the end of each line, and names them
  in the legend. The other years stay quiet.
- Home and asset pages say "percentage inactive", "not counted in any percentage" and "the range the true value falls
  in with 95% confidence". The home finding cards leave out the intervals and the test; the findings page keeps them.
- A glossary (`glossary.*` in both locales, the list in `site.glossary`) opens the method page at `#m-words`, linked
  from the home page.
- The browser check of the home page now also requires the search field and its button to end inside the first
  viewport at every size it runs.

## Rollback

Revert the commit that adds this record and rebuild the site. To keep the code and only drop the marked years and
the two sentences, set `life_table.home_points.recent` and `early` to years without a curve: `cohort_at` then returns
nothing, the first sentence is not written and no line is marked.
