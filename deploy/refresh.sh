#!/usr/bin/env bash
# Daily refresh (config refresh.*; installed by deploy/cron.sh): fetch, compute and build a new site from
# CoinMarketCap in a one-off container of the running image, then swap it in and restart the web container.
# Skips quietly when there is no API key in ../.env, or when `ambil` finds no key in the container (exit 2).
# A failure keeps the current site and sends one warning through NOTIFY_CMD. Cron-safe: absolute paths only.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
# shellcheck disable=SC1091
. ./hos.env
: "${AKTUARI_DATA_DIR:?}" "${AKTUARI_DOMAIN:?}"
uid=${AKTUARI_UID:-$(id -u)} gid=${AKTUARI_GID:-$(id -g)}
say() { echo "$(date -u +%FT%TZ) refresh: $*"; }
warn() { say "$1"; [ -z "${NOTIFY_CMD:-}" ] || "$NOTIFY_CMD" "aktuari daily refresh: $1" warn || true; }

exec 9>"$AKTUARI_DATA_DIR/.refresh.lock"
flock -n 9 || { say "another refresh is running, skipped"; exit 0; }
tag=$(cat CURRENT_TAG 2>/dev/null) || { warn "no deployed image (deploy/CURRENT_TAG missing)"; exit 1; }
# Key presence only; the value is passed to the container by --env-file and never printed.
grep -qE '^CMC_API_KEY=.+' ../.env 2>/dev/null || { say "no API key in .env, skipped"; exit 0; }

rc=0
docker run --rm --name aktuari-segar --network bridge --read-only --tmpfs /tmp --user "$uid:$gid" \
  --env-file ../.env -v "$AKTUARI_DATA_DIR:/app/data" "aktuari:$tag" \
  sh -c 'python -m aktuari ambil && python -m aktuari kira && rm -rf data/site.next \
    && python -m aktuari bina --out data/site.next' || rc=$?
[ "$rc" != 2 ] || { say "no API key reached the fetch step (exit 2), skipped"; exit 0; }
[ "$rc" = 0 ] || { warn "fetch/compute/build failed with exit $rc; the current site stays. See the refresh log."; exit 1; }

d=$AKTUARI_DATA_DIR
rm -rf "$d/site.prev"
[ ! -d "$d/site" ] || mv "$d/site" "$d/site.prev"
mv "$d/site.next" "$d/site"
docker restart aktuari >/dev/null
for _ in $(seq 6); do
  [ "$(curl -s -m 20 -o /dev/null -w '%{http_code}' "https://$AKTUARI_DOMAIN/" || true)" = 200 ] && { say "OK ($tag)"; exit 0; }
  sleep 10
done
warn "new site built but the public page is not 200; previous build kept in data/site.prev"
exit 1
