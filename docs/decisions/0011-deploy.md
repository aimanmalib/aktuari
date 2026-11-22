# 0011 — Deploy: one container, a host data folder, a daily refresh and an uptime check

Status: accepted · 2026-11-22

## Context

The site must be public at `https://aktuari.sasateguh.com` (PRD S9) behind the host's Traefik proxy and Cloudflare,
refreshed once a day at 03:00 Malaysia time (K13), with a rollback path. The fetch and compute steps (`aktuari ambil`,
`aktuari kira`) are not built yet and no API key is on the host, so the first deploy can only serve the sample build.

## Decision

- `Dockerfile`: the pinned `python:3.12-slim` digest the offline demo uses; the sample site is built into the image
  (`aktuari bina --fixture`), so a container with an empty data folder still serves a labelled page. Runs as an
  unprivileged user on a read-only root file system; the only writable paths are `/tmp` (tmpfs) and `/app/data`.
- `deploy/entrypoint.sh` serves `data/site` when a real build exists there, otherwise the image's sample build, with
  `aktuari layan --recorded` (ADR 0009, 0010): with `CMC_API_KEY` in `.env` the proof calls CoinMarketCap, without it
  the recorded keyless answers are labelled "cached" / "recorded".
- `deploy/deploy.sh` (build from `git archive HEAD` through the host's image build command, `--rollback` through a
  stopped holder container, `--status`), `deploy/compose.yaml` (service and container `aktuari`), and a Traefik file
  route with one host name per router and the proxy's `compress` middleware. The app sends `no-transform`, so the CDN
  does not re-encode and the proxy's gzip reaches the browser. The public check retries 9 × 10 s over 7 pages.
- `deploy/refresh.sh` (daily, cron): fetch, compute and build in a one-off container of the running image into
  `data/site.next`, swap it to `data/site` (previous kept as `data/site.prev`), restart the web container. No key or a
  step that exits 2 ("not built yet") = skip without a warning; any other failure keeps the current site and warns.
- `deploy/uptime.sh` (every 5 minutes, cron, until config `refresh.uptime_monitor_until`): two failures in a row
  send one warning, the first success after that a recovery note.
- `deploy/cron.sh install` writes both entries, marked `# aktuari-cron`, converting the config local time to the
  host's UTC clock; all commands use absolute paths (cron's PATH is minimal).

## Consequences

- Until K1 the public site is the sample build, labelled as such on every page.
- The image carries the sample asset pages (about 150 MB of small files); K1 measures the real build size (ADR 0008).

## Rollback

- Code: `bash deploy/deploy.sh --rollback` runs the previous image again.
- Refresh: `mv data/site data/site.bad && mv data/site.prev data/site && docker restart aktuari`.
- Remove the service: `deploy/cron.sh remove`, `docker compose -f deploy/compose.yaml down`, delete
  `aktuari.yaml` from the proxy's dynamic folder.
