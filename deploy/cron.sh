#!/usr/bin/env bash
# Host cron entries for aktuari, marked with "# aktuari-cron" so they can be replaced or removed as a block.
#   deploy/cron.sh show      print the entries
#   deploy/cron.sh install   replace this project's entries in the user's crontab
#   deploy/cron.sh remove    remove them
# install and remove need AKTUARI_CRON_TOOLS in hos.env; without it they exit 2 and leave the crontab alone.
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
# Edits go through the host's locked crontab tools (cron-buang-tag, cron-tambah-baris in AKTUARI_CRON_TOOLS): they read,
# verify and back up under one lock, so a failed read never installs an empty crontab. Exit 0 changed, 3 no change, other = refused.
ours() { if [ -n "${CRON_FAIL:-}" ]; then grep -F -- "$mark" "$CRON_FAIL" || true; else crontab -l 2>/dev/null | grep -F -- "$mark" || true; fi; }
edit() {
  [ -n "${AKTUARI_CRON_TOOLS:-}" ] || { echo "AKTUARI_CRON_TOOLS is not set in deploy/hos.env" >&2; exit 2; }
  local rc=0; "$AKTUARI_CRON_TOOLS/$1" "${@:2}" >&2 || rc=$?
  case $rc in 0|3) ;; *) echo "$1 exited $rc; crontab left unchanged" >&2; exit "$rc" ;; esac
}
case "${1:-show}" in
  show) entries ;;
  install) mkdir -p "$log"
    if [ "$(ours)" != "$(entries)" ]; then mapfile -t want < <(entries); edit cron-buang-tag "$mark"; edit cron-tambah-baris "$mark" "${want[@]}"; fi
    ours ;;
  remove) edit cron-buang-tag "$mark" ;;
  *) echo "usage: cron.sh [show|install|remove]"; exit 2 ;;
esac
