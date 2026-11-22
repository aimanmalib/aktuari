#!/bin/sh
# Container start: serve the newest real build (data/site, written by deploy/refresh.sh) when there is one,
# otherwise the sample build baked into the image. The live proof answers recorded keyless responses when no key
# is set, labelled "cached" / "recorded" (ADR 0010); with CMC_API_KEY set it calls CoinMarketCap (ADR 0009).
# With arguments it runs them instead (deploy/refresh.sh uses the image for fetch, compute and build).
set -eu
[ "$#" -eq 0 ] || exec "$@"
site=/app/data/site
[ -f "$site/index.html" ] || site=/app/_site
exec python -m aktuari layan --site "$site" --recorded
