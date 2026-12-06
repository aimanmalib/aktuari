## What is measured

Aktuari counts every asset CoinMarketCap lists under each of its three listing statuses: active, inactive and untracked. CoinMarketCap added untracked in API v1.15.0 on 10 July 2019, as a state between active and inactive. This census gives the share active out of all listed assets, for the whole catalogue and for each calendar year added. It is on the home page and the cohorts page.

The inactive share is the second view. For every asset CoinMarketCap lists as active or inactive, Aktuari reads the date CoinMarketCap added it and its listing status at the snapshot. The share is the number of inactive assets divided by the number of assets in the group. It is computed for the whole catalogue and for each quarter added, primary tag and chain.

The quarter chart reads as the catalogue's age profile: assets added in 2014 have had twelve years to become inactive, assets added this year a few months. It is not a forecast for any asset.

## Why a share and not a lifetime

The plan was a Kaplan–Meier life table: how long assets stay active, from their first data point to the day they became inactive. The map endpoint gives no date for when an asset became inactive: it returns no first or last data point for any inactive asset, and the info endpoint has no field for it (see the API feedback page). So the inactive share is measured at one date. The historical listings endpoint does give the months each asset was in CoinMarketCap's ranking, which is enough for a life table of time ranked; that table is not built here yet. The Kaplan–Meier code and its tests stay in the repository for it.

## Findings within one year added

The inactive share mostly measures when an asset was added: CoinMarketCap gave the inactive status to most assets added before 2019 and lists newer assets it does not track as untracked. Comparing groups across years therefore compares label eras. A finding on this site compares two chain groups, or two tag groups, added in the same calendar year, on the share active out of every listed asset of that year and group, untracked included. The thresholds are in the definitions above and in one config file; they were set before the comparison and are not changed to reach a number of findings. Tags are CoinMarketCap's own, and an ecosystem tag may be added when CoinMarketCap starts tracking an asset, so a tag finding can partly reflect how tags are given. The current year is left out, because a listing added in the last months may not have market data yet.

## Groups with no token platform

An asset with no `platform` is in the group "No token platform", not "native coin": in 2026 CoinMarketCap added hundreds of listings named "… (Derivatives)" (futures and pre-market listings) with no platform. Those listings form a chain group of their own; the count is in the definitions above.

## Shared symbols

CoinMarketCap identifies an asset by its id. The symbol is not unique, so Aktuari uses the id everywhere and the symbols page counts how many listed assets share a symbol with another.

## Intervals

Each share carries a 95% Wilson score interval. Unlike the plain normal interval it stays between 0% and 100% and keeps its coverage for groups whose share is near 0% or 100%, which is where most recent quarters are. A group with fewer assets than the minimum on this page gets no share, only its counts.

## What "inactive" means

Inactive on CoinMarketCap means CoinMarketCap no longer tracks a market for the asset. A project can keep running, move to another chain or rename itself. Untracked assets, which CoinMarketCap lists without tracking them, are counted on their own and left out of every inactive share. The two statuses split by date added: most inactive assets were added before 2019 and most untracked assets in 2019 or later (the counts are in the definitions above). An inactive share for a recent group is therefore small partly because its assets that are not active are mostly untracked. Aktuari describes the catalogue; it does not rate coins or suggest buying or selling any of them.
