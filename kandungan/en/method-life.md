## The life table

The life table measures time in CoinMarketCap's monthly ranking, not time active. Aktuari asked the historical listings endpoint for the ranking on the first day of every month since May 2013, at full depth, page by page, and kept a receipt for every answer. An asset's time starts in the first month it is ranked. It ends after the last month it is ranked, but only once it has been missing from the latest monthly rankings set in the definitions above; until then it counts as still ranked. A month missing in between does not end it.

The curves are Kaplan–Meier estimates with Greenwood log-log 95% intervals, the same code as the rest of the site, and the chain comparisons use the log-rank test. Chains are compared only within one year of entry, so that two groups have had the same time to leave the ranking. A chain group is the asset's chain today.

Leaving the ranking is not the same as the project ending: CoinMarketCap ranks assets it tracks a market for. The rankings were fetched on 6 December 2026 with the event's Startup plan. The Basic plan reaches back twelve months, so these rankings cannot be fetched again on it, and the table is not refreshed with the daily snapshot.
