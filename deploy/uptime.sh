#!/usr/bin/env bash
# Uptime check (installed by deploy/cron.sh, every few minutes): the public home page must answer 200.
# Two failures in a row send one warning; the first success after that sends a recovery note. Stops by itself
# after config refresh.uptime_monitor_until. State: deploy/.uptime-state (not tracked). Cron-safe.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
# shellcheck disable=SC1091
. ./hos.env
: "${AKTUARI_DOMAIN:?}"
until_utc=$(/usr/bin/python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["refresh"]["uptime_monitor_until"])' ../config/aktuari.json)
[ "$(date -u +%s)" -le "$(date -u -d "$until_utc" +%s)" ] || exit 0
notify() { [ -z "${NOTIFY_CMD:-}" ] || "$NOTIFY_CMD" "$1" "$2" || true; }

code=$(curl -s -m 20 -o /dev/null -w '%{http_code}' "https://$AKTUARI_DOMAIN/" || true)
{ read -r fails alerted < .uptime-state; } 2>/dev/null || { fails=0; alerted=0; }
if [ "$code" = 200 ]; then
  [ "$alerted" = 0 ] || notify "aktuari is back: https://$AKTUARI_DOMAIN/ answers 200 again." info
  echo "0 0" > .uptime-state; exit 0
fi
fails=$((fails + 1))
if [ "$fails" -ge 2 ] && [ "$alerted" = 0 ]; then
  notify "aktuari is down: https://$AKTUARI_DOMAIN/ answered $code twice in a row. Check 'deploy/deploy.sh --status'; undo the last deploy with 'deploy/deploy.sh --rollback'." warn
  alerted=1
fi
echo "$fails $alerted" > .uptime-state
