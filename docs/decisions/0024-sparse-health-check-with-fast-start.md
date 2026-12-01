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

## Result

Measured on the live container after deploying `129a346`:

- Docker reports `Interval` 120 s, `StartPeriod` 30 s, `StartInterval` 2 s, `Retries` 3.
- Time from container start to the first passing check: 2.8 s.
- Health-check CPU over a 300-second window: 0.015 cores before, 0.001 cores after (about 0.35 s to about 0.10 s
  of CPU per check).
- Every public page returned 200 after the deploy.

## Rollback

Run `deploy/deploy.sh --rollback` to return to the previous image and settings. To undo in code, revert the commit
and run `deploy/deploy.sh`.
