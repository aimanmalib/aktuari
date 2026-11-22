#!/usr/bin/env bash
# Full offline gate, run in CI and locally: config + locale check, lint, unit tests, and a secret scan of the
# whole git history. No API key and no network access to CoinMarketCap are needed.
#
# The unit test step must prove tests ran: it fails when unittest reports 0 tests or any skipped test.
set -euo pipefail
cd "$(dirname "$0")/.."

# Git hooks export GIT_* pointing at the real repository; tests that run git in temp folders must not inherit them.
while IFS= read -r name; do unset "$name"; done < <(env | sed -n 's/^\(GIT_[A-Z_]*\)=.*/\1/p')
export NO_COLOR=1 AKTUARI_REQUIRE_GITLEAKS=1

GITLEAKS_VERSION=8.30.1
GITLEAKS_SHA256=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

fail() { printf 'gate FAILED: %s\n' "$1" >&2; exit 1; }

if ! command -v gitleaks >/dev/null; then
  url="https://github.com/gitleaks/gitleaks/releases/download/v$GITLEAKS_VERSION/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"
  curl -fsSL --retry 3 -o "$WORK/gitleaks.tgz" "$url"
  echo "$GITLEAKS_SHA256  $WORK/gitleaks.tgz" | sha256sum -c --quiet - || fail "gitleaks checksum mismatch"
  mkdir -p "$WORK/bin" && tar -xzf "$WORK/gitleaks.tgz" -C "$WORK/bin" gitleaks
  export PATH="$WORK/bin:$PATH"
fi
echo "gitleaks $(gitleaks version)"

command -v uv >/dev/null || fail "uv is required (https://docs.astral.sh/uv/)"
uv sync --frozen --quiet

start=$(date +%s)
make check 2>&1 | tee "$WORK/check.log"
elapsed=$(( $(date +%s) - start ))

summary=$(grep -E '^Ran [0-9]+ tests? in ' "$WORK/check.log" | tail -n 1 || true)
[ -n "$summary" ] || fail "no unittest summary line (did any test run?)"
ran=$(sed -E 's/^Ran ([0-9]+) .*/\1/' <<<"$summary")
result=$(grep -E '^(OK|FAILED)' "$WORK/check.log" | tail -n 1)
[ "$ran" -ge 1 ] || fail "0 tests ran"
[[ "$result" == OK* ]] || fail "unit tests: $result"
! grep -qE 'skipped=' <<<"$result" || fail "unit tests skipped: $result (no skips allowed)"
echo "make check: $ran tests, $result, ${elapsed}s"
[ "$elapsed" -lt 60 ] || fail "make check took ${elapsed}s (limit 60 s)"

gitleaks git --redact --no-banner --config config/gitleaks.toml . || fail "secret scan found a leak in the git history"
echo "gate: OK"
