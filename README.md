# Aktuari

Mortality tables for every coin CoinMarketCap has ever tracked.

Built for **Build with CMC: API Hackathon Round 2** (DoraHacks, November–December 2026). Work in progress.

## Try it offline

Needs Docker only. No API key, no calls to CoinMarketCap: the site is built from bundled sample data.

```sh
demo/run.sh            # prints a local URL; Ctrl-C stops and removes the container
demo/run.sh --check    # start, check /, /ms/ and /api/bukti/24478, stop
```

`/api/bukti/24478` returns a real keyless CoinMarketCap answer recorded on 2026-11-22 with its receipt, labelled
`"source": "cached"`, `"reason": "recorded"`. With a key, `aktuari layan` calls the API live instead.

## Development

Requires Python 3.12, [uv](https://docs.astral.sh/uv/) and, for the secret scan, [gitleaks](https://github.com/gitleaks/gitleaks).

```sh
uv sync            # developer tools (ruff, playwright)
make check         # config + locale check, lint, unit tests (offline)
make hooks         # block commits that contain secrets
bash scripts/gerbang-ujian.sh   # the full CI gate, including a secret scan of the history
```

Changeable values live in `config/aktuari.json`; interface text lives in `locales/en.json` and `locales/ms.json`.
Copy `.env.example` to `.env` (mode 600) for an API key. Licence: MIT.
