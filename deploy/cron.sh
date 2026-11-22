#!/usr/bin/env bash
# Host cron entries for aktuari, marked with "# aktuari-cron" so they can be replaced or removed as a block.
#   deploy/cron.sh show      print the entries
#   deploy/cron.sh install   replace this project's entries in the user's crontab
#   deploy/cron.sh remove    remove them
# The refresh runs daily at config refresh.daily_time_local in refresh.timezone, converted to the host's UTC clock.
# Cron runs with PATH=/usr/bin:/bin, so every command uses an absolute path. Logs go to AKTUARI_LOG_DIR.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
# shellcheck disable=SC1091
. "$here/hos.env"
log=${AKTUARI_LOG_DIR:-$here/../state/log}
mark="# aktuari-cron"
minute_hour=$(/usr/bin/python3 -I - "$here/../config/aktuari.json" <<'PY'
import datetime as dt, json, sys, zoneinfo
r = json.load(open(sys.argv[1]))["refresh"]
h, m = map(int, r["daily_time_local"].split(":"))
t = dt.datetime.combine(dt.date.today(), dt.time(h, m), zoneinfo.ZoneInfo(r["timezone"])).astimezone(dt.timezone.utc)
print(t.minute, t.hour)
PY
)
entries() {
  echo "$minute_hour * * * /bin/bash $here/refresh.sh >> $log/refresh.log 2>&1 $mark"
  echo "*/${AKTUARI_UPTIME_MINUTES:-5} * * * * /bin/bash $here/uptime.sh >> $log/uptime.log 2>&1 $mark"
}
current() { crontab -l 2>/dev/null | grep -vF "$mark" || true; }
case "${1:-show}" in
  show) entries ;;
  install) mkdir -p "$log"; { current; entries; } | crontab -; crontab -l | grep -F "$mark" ;;
  remove) current | crontab - ;;
  *) echo "usage: cron.sh [show|install|remove]"; exit 2 ;;
esac
