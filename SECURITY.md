# Security policy

## Reporting a vulnerability

Please use [GitHub private vulnerability reporting](https://github.com/aimanmalib/aktuari/security/advisories/new).
It reaches only the maintainer. Do not open a public issue for a security problem.

## What matters most here

- **The CoinMarketCap API key.** It is read from the `CMC_API_KEY` environment variable only. Receipts, logs and the
  `/api/bukti/<id>` answer show `$CMC_API_KEY`, never the value. A pre-commit hook and CI scan for secrets.
- **The proof endpoint.** `/api/bukti/<id>` spends the server's API credits. It is rate limited globally and per IP,
  caches each answer for 15 minutes, and trusts `CF-Connecting-IP` only when the connecting peer is in a Cloudflare
  range listed in `config/aktuari.json`.

Supported version: the latest commit on `main`.
