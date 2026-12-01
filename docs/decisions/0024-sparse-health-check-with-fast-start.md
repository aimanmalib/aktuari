# 0024 — Sparse health check with a fast start

Status: accepted · 2026-12-01

## Context

The web container's health check started a full Python interpreter every 30 seconds to fetch the home page. The
container runs read-only with `PYTHONDONTWRITEBYTECODE=1`, and the official slim base image ships without
standard-library bytecode, so each check also compiled `urllib` and its imports from source. On a shared host this
idle cost adds up across containers, and a 30-second check gives no benefit over a slower one for a static site
with an automatic restart policy.

## Decision

- `deploy/compose.yaml`: `interval: 120s`, `retries: 3` (unchanged), `start_period: 30s`, `start_interval: 2s`.
  The check command is unchanged and still fetches the real home page. While the container starts, Docker checks
  every 2 seconds, so a deploy still sees "healthy" within seconds instead of waiting a full interval.
- `Dockerfile`: `python -m compileall` over the standard library, run as root before `USER`, so the health check
  imports precompiled modules from the read-only image.
- `tests/test_deploy.py` checks both: the interval, retries, start period and start interval bounds, and that
  `compileall` runs before `USER`.

## Rollback

Run `deploy/deploy.sh --rollback` to return to the previous image and settings. To undo in code, revert the commit
and run `deploy/deploy.sh`.
