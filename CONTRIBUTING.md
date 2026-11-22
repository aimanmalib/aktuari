# Contributing

Thanks for helping. Aktuari publishes statistics about other people's coins, so a change to how a number is counted,
labelled or worded gets extra scrutiny.

## Set up

Python 3.12 and [uv](https://docs.astral.sh/uv/). The product uses the standard library only; uv installs the developer
tools (ruff, Playwright). Docker is needed only for the one-command demo.

```sh
uv sync
make check                       # config and locale check, lint, unit tests, sample site build (offline)
make hooks                       # block commits that contain secrets
bash scripts/gerbang-ujian.sh    # what CI runs, including a secret scan of the history
demo/run.sh --check              # the offline demo in Docker
```

No CoinMarketCap key is needed for any of these. Tests use small recorded fixtures and a synthetic catalogue.

## Before you open a pull request

- Run `make check`; CI runs `scripts/gerbang-ujian.sh`.
- Values that may change (thresholds, groups, schedules, limits) go in `config/aktuari.json`, not in code.
- Interface text goes in `locales/en.json` and `locales/ms.json` with the same keys; longer text in `kandungan/en/` and
  `kandungan/ms/`.
- A change to a statistic needs a test against `tests/fixtures/km_reference.json` or a new fixture that fails without
  your change.
- Never commit an API key or a bulk copy of CoinMarketCap data. Fixtures keep only the fields the code reads and the
  receipt of the call that produced them.
- Public wording says "inactive on CoinMarketCap", not "dead", and makes no price prediction or buy/sell suggestion.
- One topic per pull request; describe how you tested it.

## Reporting security issues

Please don't open a public issue. Use
[private vulnerability reporting](https://github.com/aimanmalib/aktuari/security/advisories/new).

By contributing you agree that your contribution is licensed under the [MIT License](LICENSE) and that you follow the
[Code of Conduct](CODE_OF_CONDUCT.md).
