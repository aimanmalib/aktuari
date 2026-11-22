#!/usr/bin/env bash
# Offline demo: build the site from the bundled sample fixture and serve it, with Docker as the only requirement.
# No API key and no network calls to CoinMarketCap. /api/bukti/<id> answers from one recorded keyless response,
# labelled "cached" / "recorded" (config proof.recorded); other ids reply "no_key".
#
#   demo/run.sh            serve until Ctrl-C, then remove the container
#   demo/run.sh --check    start, check /, /ms/ and /api/bukti/<id>, stop; exit 0 only if all pass
#   demo/run.sh --port N   use host port N (default: a free port Docker picks, or AKTUARI_DEMO_PORT)
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo=$(cd "$here/.." && pwd)
# shellcheck source=demo/demo.conf
image=${AKTUARI_DEMO_IMAGE:-$(. "$here/demo.conf" && echo "$AKTUARI_DEMO_IMAGE")}
port=${AKTUARI_DEMO_PORT:-$(. "$here/demo.conf" && echo "$AKTUARI_DEMO_PORT")}
wait_seconds=${AKTUARI_DEMO_WAIT_SECONDS:-$(. "$here/demo.conf" && echo "$AKTUARI_DEMO_WAIT_SECONDS")}
proof_id=${AKTUARI_DEMO_PROOF_ID:-$(. "$here/demo.conf" && echo "$AKTUARI_DEMO_PROOF_ID")}
check=0

while [ $# -gt 0 ]; do
  case "$1" in
    --check) check=1 ;;
    --port) port=${2:?--port needs a number}; shift ;;
    -h|--help) sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "demo: unknown option $1 (try --help)" >&2; exit 2 ;;
  esac
  shift
done
case "$port" in ''|[0-9]*) ;; *) echo "demo: --port must be a number" >&2; exit 2 ;; esac
command -v docker >/dev/null || { echo "demo: Docker is required" >&2; exit 1; }

name="aktuari-demo-$$"
cleanup() { docker rm -fv "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# The repository is mounted read-only; the built site lives in a tmpfs that disappears with the container.
docker run -d --name "$name" --init \
  -p "127.0.0.1:${port}:8080" \
  -v "$repo:/app:ro" -w /app --tmpfs /work \
  -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONUNBUFFERED=1 \
  "$image" sh -c 'python -m aktuari bina --fixture --out /work/site \
    && exec python -m aktuari layan --site /work/site --host 0.0.0.0 --port 8080 --recorded' >/dev/null

url="http://$(docker port "$name" 8080/tcp | head -n 1)"

# Probe from inside the container, so the host needs nothing but Docker.
probe() {
  docker exec "$name" python -c '
import json, sys, urllib.error, urllib.request
base, proof_id = "http://127.0.0.1:8080", sys.argv[1]
def get(path):
    try:
        with urllib.request.urlopen(base + path, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
if sys.argv[2] == "up":
    sys.exit(0 if get("/")[0] == 200 else 1)
failed = []
for path in ("/", "/ms/"):
    status = get(path)[0]
    print(f"{path} {status}")
    failed += [path] if status != 200 else []
status, body = get(f"/api/bukti/{proof_id}")
doc = json.loads(body or b"{}")
source, reason = doc.get("source"), doc.get("reason")
print(f"/api/bukti/{proof_id} {status} source={source} reason={reason}")
if (status, source, reason) != (200, "cached", "recorded"):
    failed.append("/api/bukti")
sys.exit(1 if failed else 0)
' "$proof_id" "$1"
}

deadline=$((SECONDS + wait_seconds))
until probe up >/dev/null 2>&1; do
  if [ "$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null)" != true ] || [ $SECONDS -ge $deadline ]; then
    echo "demo: the site did not start; container log:" >&2
    docker logs --tail 40 "$name" >&2 || true
    exit 1
  fi
  sleep 1
done

if [ $check = 1 ]; then
  if probe all; then echo "demo: OK ($url)"; exit 0; fi
  echo "demo: check FAILED" >&2
  exit 1
fi

echo "Aktuari demo (sample data, no API key): $url"
echo "Recorded proof: $url/api/bukti/$proof_id    Stop: Ctrl-C"
docker logs -f "$name" || true
# Still running = the log follow was interrupted (Ctrl-C); otherwise the server itself exited.
[ "$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null)" = true ] && exit 130
echo "demo: the server exited" >&2
exit 1
