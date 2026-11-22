#!/usr/bin/env bash
# Deploy aktuari as one web container behind the host's reverse proxy.
#   deploy/deploy.sh              build HEAD from a clean `git archive`, run it, install the route, verify
#   deploy/deploy.sh --rollback   run the previous image again (held by the stopped `aktuari-undur` container)
#   deploy/deploy.sh --status     container, tags, rollback image and the public status of every checked page
# Verification: every page in CHECK_PATHS through the public URL (waits and retries: a new route or certificate
# can take a little while), plus the `no-transform` cache header on HTML.
# Host values live in deploy/hos.env (not tracked; see deploy/hos.env.example).
set -euo pipefail
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
cd "$(dirname "$SELF")"
[ -r hos.env ] || { echo "deploy/hos.env missing (copy hos.env.example)"; exit 1; }
# shellcheck disable=SC1091
. ./hos.env
: "${AKTUARI_NETWORK:?}" "${AKTUARI_DOMAIN:?}" "${AKTUARI_DATA_DIR:?}" "${PROXY_CONTAINER:?}" "${PROXY_DYNAMIC_DIR:?}" "${CERT_RESOLVER:?}"
BUILD_CMD=${BUILD_CMD:-docker build}
MIN_FREE_GB=${MIN_FREE_GB:-20}
export AKTUARI_NETWORK AKTUARI_DATA_DIR AKTUARI_UID="${AKTUARI_UID:-$(id -u)}" AKTUARI_GID="${AKTUARI_GID:-$(id -g)}"
DC="docker compose -f compose.yaml"
URL="https://$AKTUARI_DOMAIN"
HOLDER=aktuari-undur
CHECK_PATHS=(/ /ms/ /cari/ /nasib/ /kaedah/ /resit/ /maklum-balas/ /cari /nasib /kaedah /resit /maklum-balas)

# Certificates use the HTTP-01 challenge: a name that does not resolve fails it.
dns_ok() { getent ahosts "$AKTUARI_DOMAIN" >/dev/null; }
code_of() { curl -s -m 20 -o /dev/null -w '%{http_code}' "$URL$1" || true; }

check_public() {  # prints one line per page; returns non-zero when any page is not 200 or HTML lacks no-transform
  local bad=0 path code cc
  for path in "${CHECK_PATHS[@]}"; do
    code=$(code_of "$path"); echo "  $path $code"; [ "$code" = 200 ] || bad=1
  done
  cc=$(curl -s -m 20 -D - -o /dev/null "$URL/" | tr -d '\r' | grep -i '^cache-control:' || true)
  echo "  / ${cc:-no cache-control header}"
  grep -qi 'no-transform' <<<"$cc" || bad=1
  return "$bad"
}

hold_previous() {  # $1 = image ID the replaced container ran: keep it by ID in a stopped container
  local prev id=${1:-}
  prev=$(cat PREVIOUS_TAG 2>/dev/null) || { echo "note: first deploy, no rollback image yet"; return 0; }
  [ -n "$id" ] || id=$(docker image inspect -f '{{.Id}}' "aktuari:$prev" 2>/dev/null) || id=""
  [ -n "$id" ] || { echo "WARNING: rollback image aktuari:$prev not found; --rollback will fail" >&2; return 1; }
  docker rm -fv "$HOLDER" >/dev/null 2>&1 || true
  docker tag "$id" "aktuari:$prev"
  docker create --name "$HOLDER" --network none --restart no --label "sasateguh.tag=$prev" "aktuari:$prev" >/dev/null
  echo "rollback image held: aktuari:$prev (${id:7:12})"
}

mode=${1:-deploy}
case "$mode" in
  --status)
    $DC ps
    echo "current $(cat CURRENT_TAG 2>/dev/null || echo -) · previous $(cat PREVIOUS_TAG 2>/dev/null || echo -)"
    docker inspect -f 'rollback holder: {{index .Config.Labels "sasateguh.tag"}}' "$HOLDER" 2>/dev/null || echo "rollback holder: none"
    check_public || true; exit 0 ;;
  --rollback)
    dns_ok || { echo "$AKTUARI_DOMAIN does not resolve, nothing was changed"; exit 1; }
    TAG=$(cat PREVIOUS_TAG 2>/dev/null) || { echo "no PREVIOUS_TAG"; exit 1; }
    if ! docker image inspect "aktuari:$TAG" >/dev/null 2>&1; then
      id=$(docker inspect -f '{{.Image}}' "$HOLDER" 2>/dev/null) || { echo "image aktuari:$TAG is gone"; exit 1; }
      docker tag "$id" "aktuari:$TAG"
    fi
    [ -r CURRENT_TAG ] && cp CURRENT_TAG PREVIOUS_TAG ;;
  deploy)
    dns_ok || { echo "$AKTUARI_DOMAIN does not resolve: create the DNS record first, nothing was changed"; exit 1; }
    [ -z "$(git -C .. status --porcelain)" ] || { echo "working tree not clean: commit first (the image is built from HEAD)"; exit 1; }
    free=$(df -BG --output=avail / | tail -1 | tr -dc 0-9)
    [ "$free" -ge "$MIN_FREE_GB" ] || { echo "less than ${MIN_FREE_GB} GB free on /, stopping"; exit 1; }
    TAG=$(git -C .. rev-parse --short HEAD)-$(date -u +%Y%m%d%H%M)
    ctx=$(mktemp -d); trap 'rm -rf "$ctx"' EXIT
    git -C .. archive HEAD | tar -x -C "$ctx"   # clean tree: untracked and ignored files never reach the image
    $BUILD_CMD -t "aktuari:$TAG" "$ctx"
    [ -r CURRENT_TAG ] && cp CURRENT_TAG PREVIOUS_TAG ;;
  *) echo "usage: deploy.sh [--rollback|--status]"; exit 2 ;;
esac

# Made here so Docker does not create the bind folder as root.
mkdir -p "$AKTUARI_DATA_DIR"
old_id=$(docker inspect -f '{{.Image}}' aktuari 2>/dev/null || true)
AKTUARI_TAG=$TAG $DC up -d --force-recreate aktuari
echo "$TAG" > CURRENT_TAG

route=$(mktemp)
sed -e "s|@DOMAIN@|$AKTUARI_DOMAIN|g" -e "s|@CERT_RESOLVER@|$CERT_RESOLVER|g" traefik.yaml.tmpl > "$route"
chmod 644 "$route"
docker cp "$route" "$PROXY_CONTAINER:$PROXY_DYNAMIC_DIR/aktuari.yaml"; rm -f "$route"

for _ in $(seq 30); do [ "$(docker inspect -f '{{.State.Health.Status}}' aktuari)" = healthy ] && break; sleep 3; done
no_rollback=0; [ "$mode" = --rollback ] || hold_previous "$old_id" || no_rollback=1

# Keep only the current and previous images of this project; the host disk is shared.
docker images aktuari --format '{{.Tag}}' | grep -vxF -e "$TAG" -e "$(cat PREVIOUS_TAG 2>/dev/null || echo -)" \
  | sed 's/^/aktuari:/' | xargs -r docker rmi >/dev/null 2>&1 || true

ok=1
for attempt in $(seq 9); do
  echo "public check $attempt:"
  if check_public; then ok=0; break; fi
  sleep 10
done
echo "tag $TAG"
[ "$ok" = 0 ] || { echo "public check failed: check the certificate and route; undo with deploy/deploy.sh --rollback"; exit 1; }
[ "$no_rollback" = 0 ] || { echo "live, but no rollback image is held (warning above)"; exit 1; }
