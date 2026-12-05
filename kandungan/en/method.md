## What is measured

Aktuari counts every asset CoinMarketCap lists under each of its three listing statuses: active, inactive and untracked. CoinMarketCap added untracked in API v1.15.0 on 10 July 2019, as a state between active and inactive. This census gives the share active out of all listed assets, for the whole catalogue and for each calendar year added. It is on the home page and the cohorts page.

The inactive share is the second view. For every asset CoinMarketCap lists as active or inactive, Aktuari reads the date CoinMarketCap added it and its listing status at the snapshot. The share is the number of inactive assets divided by the number of assets in the group. It is computed for the whole catalogue and for each quarter added, primary tag and chain.

The quarter chart reads as the catalogue's age profile: assets added in 2014 have had twelve years to become inactive, assets added this year a few months. It is not a forecast for any asset.

## Why a share and not a lifetime

The plan was a Kaplan–Meier life table: how long assets stay active, from their first data point to the day they became inactive. CoinMarketCap gives no date for when an asset became inactive: the map endpoint returns no first or last data point for any inactive asset, and the info endpoint has no field for it (see the API feedback page). Without that date there is no lifetime to draw, so Aktuari reports the share at one date instead. The Kaplan–Meier code and its tests stay in the repository for the day an end date becomes available.

## Intervals

Each share carries a 95% Wilson score interval. Unlike the plain normal interval it stays between 0% and 100% and keeps its coverage for groups whose share is near 0% or 100%, which is where most recent quarters are. A group with fewer assets than the minimum on this page gets no share, only its counts.

## What "inactive" means

Inactive on CoinMarketCap means CoinMarketCap no longer tracks a market for the asset. A project can keep running, move to another chain or rename itself. Untracked assets, which CoinMarketCap lists without tracking them, are counted on their own and left out of every inactive share. The two statuses split by date added: most inactive assets were added before 2019 and most untracked assets in 2019 or later (the counts are in the definitions above). An inactive share for a recent group is therefore small partly because its assets that are not active are mostly untracked. Aktuari describes the catalogue; it does not rate coins or suggest buying or selling any of them.
