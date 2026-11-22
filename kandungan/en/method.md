## The estimator

Each asset is followed from its birth to the day it became inactive on CoinMarketCap, or to the snapshot if it is still active. Assets that are still active have not failed yet; dropping them, or treating them as survivors for ever, would bias the answer. The Kaplan–Meier estimator uses them for exactly as long as they were observed.

The curve starts at 100% and steps down each month in which some assets became inactive. At every step the drop is the share of the assets still observed at that moment that became inactive then.

## Intervals

The shaded band is a pointwise 95% confidence interval. Its width comes from Greenwood's variance, computed on the log-log scale so the band stays between 0% and 100%. The median lifetime is the first month the curve reaches 50%; its interval is the same rule applied to the two edges of the band.

The calculation is checked against an independent reference implementation; the largest difference on four test sets is below one in a trillion (see `docs/TEST-RESULTS.md`, H2).

## What "inactive" means

Inactive on CoinMarketCap means CoinMarketCap no longer tracks a market for the asset. A project can keep running, move to another chain or rename itself. An asset that becomes active again is counted and reported. Aktuari describes the catalogue; it does not rate coins or suggest buying or selling any of them.
