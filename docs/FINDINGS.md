# Findings beyond the README

The README lists the five strongest results. These are the rest, from the same snapshot of 7 December 2026,
19:00 UTC; the live site refreshes every night at 03:00 Malaysia time, so they move a little each day. Measurements:
[`TEST-RESULTS.md`](TEST-RESULTS.md).

- **Census:** CoinMarketCap lists 39,422 assets: 7,754 active, 1,751 inactive and 29,917 untracked. 7,754 of the
  39,422 are active today: 19.7% (95% interval 19.3–20.1%).
- **By year added:** for each year from 2014 to 2023, between 7.4% and 17.3% of that year's additions are active
  today. 910 of the 7,963 assets added in 2021 are active (11.4%); 1,800 of the 3,544 added in 2026 (50.8%).
- **Inactive or untracked:** the API changelog introduces untracked on 10 July 2019 (v1.15.0). 1,620 of the 1,751
  inactive assets were added before 2019; 28,485 of the 29,917 untracked assets were added in 2019 or later. Of the
  29,917 untracked assets, 24,680 were in a monthly ranking at least once and 5,237 never were.
- **Inactive share:** among assets that are active or inactive, 1,751 of 9,505 are inactive on CoinMarketCap: 18.4%
  (95% interval 17.7–19.2%). Untracked assets are listed without a market and are left out of this share.
- **Groups:** 32 quarters added, 9 tags and 10 chains have at least 100 active or inactive assets and get a share.
- **Findings:** the two life-table chain findings and the fate finding (both in the README) lead. Three pairs pass the
  same-year rule (two chain or two tag groups added in the same year, active out of every listed asset; ADR 0029). Of
  the assets added in 2022, 14.0% on Ethereum are active today (167 of 1,189) against 4.0% with no token platform (20
  of 505). The other two compare tags and sit under "Tags mostly mark tracked assets": 89.5% of active assets carry
  one of the 12 tags the method groups by, against 33.0% of untracked and 1.8% of inactive ones, so pairs with the
  "No listed tag" group are left out (ADR 0037). The older inactive-share pair sits under "Inactive is a label
  CoinMarketCap used before 2019".
- **Symbols:** 18,366 of the 39,422 listed assets share their symbol with another asset; 9 active assets use BTC.
- **One full fetch:** 407 calls and 396 credits on 7 December, one call at a time; the whole nightly refresh, from
  the first call to the new site, took 16 minutes.
