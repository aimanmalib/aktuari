# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [1.0.0] - 2026-12-03

First release, entered in Build with CMC: API Hackathon Round 2.

### Added

- CoinMarketCap API client on the Python standard library: keyed or keyless, paced, retry with back-off on 429 and
  5xx, one receipt per HTTP response (endpoint, parameters without the key, time, status, `credit_count`, SHA-256).
- Kaplan–Meier with Greenwood log-log 95% bands, median with interval, and log-rank for two or more groups, checked
  against a `lifelines` reference fixture.
- Groups by quarter of birth, tag and chain; findings chosen by fixed rules; the fate of each year's top 100.
- Static site in English and Malay: home, cohorts, fate table, findings, method, receipts, API feedback, search and one
  page per asset, with SVG charts drawn on the server and CSV downloads of derived statistics.
- `aktuari layan`: serves the site and `/api/bukti/<id>`, a rate-limited, cached live call to
  `/v2/cryptocurrency/info`.
- `demo/run.sh`: the whole site from sample data in Docker, no key needed.
- Deploy to https://aktuari.sasateguh.com with rollback, a daily refresh and an uptime check.
- `FEEDBACK.md`: notes on the CoinMarketCap API with a `curl` for each issue and the receipt of each response it
  cites; the site's API feedback page shows the same file.
- README for judges, contributing guide, code of conduct, security policy, issue and pull request templates.

### Changed

- The web container's health check runs every 120 s instead of 30 s, every 2 s during start-up, and the image
  carries precompiled standard-library bytecode so each check is cheaper (decision 0024).
- `deploy/cron.sh install|remove` edit the crontab through the host's locked tools `cron-buang-tag` and
  `cron-tambah-baris` (folder `AKTUARI_CRON_TOOLS` in `deploy/hos.env`) instead of `crontab -l | grep -v | crontab -`:
  a failed read no longer installs an empty crontab, and lines that are already right are not rewritten.
- README: "Where it stands today" carries the numbers of the 2 December 2026 snapshot with their date, and the
  judges' 60-second check is titled for judges.
