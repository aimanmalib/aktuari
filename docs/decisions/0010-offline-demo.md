# 0010 — Offline demo with Docker only and a recorded proof answer

Status: accepted · 2026-11-22

## Context

PRD §8 M3 asks for a local demo that a judge can run with one command, without an API key. The site can be built from
the bundled sample fixture (`aktuari bina --fixture`, ADR 0006), but `/api/bukti/<id>` needs a key: without one it
replies `503 no_key` (ADR 0009), so the demo would show the live-call feature only as an error. The repository already
holds real keyless CoinMarketCap answers with receipts (`tests/fixtures/keyless/`, ADR 0002), among them one
`/v2/cryptocurrency/info?symbol=PEPE` response that lists 33 assets.

## Decision

- `demo/run.sh` runs the stock `python:3.12-slim` image, pinned by digest in `demo/demo.conf`, with the repository
  mounted read-only and the built site in a tmpfs. It builds nothing and installs nothing: the package is the standard
  library only. Docker is the only host requirement; `--check` probes from inside the container, so not even `curl`.
- Default host port: a free port Docker picks on 127.0.0.1 (`--port N` or `AKTUARI_DEMO_PORT` to choose). The
  container has a per-run name and is removed with its anonymous volumes on exit, failure, Ctrl-C or TERM.
- `aktuari layan --recorded` loads the response named in config `proof.recorded`. With no key, `/api/bukti/<id>` for an
  id in that response answers `200` with `"source": "cached"`, `"reason": "recorded"`, the receipt the response was
  fetched under, the request that was really made (`symbol=PEPE`, keyless URL, no key header) and the age counted from
  the receipt's fetch time. Other ids keep the `no_key` reply. With a key the recording is never used, even when a
  limit refuses a call, so the deployed site cannot show a recorded answer as a live one.
- The committed response must match the receipt's `fixture_sha256`; an edited file stops `layan` instead of being shown.
- `--check` passes only if `/`, `/ms/` and `/api/bukti/<AKTUARI_DEMO_PROOF_ID>` answer as above.

## Consequences

- The sample site's asset ids are synthetic, so the proof button on a sample asset page still replies `no_key`; the
  recorded answer is reached at `/api/bukti/24478` (and the other 32 PEPE ids). The README points there.
- The demo shows a CoinMarketCap answer from 2026-11-22, labelled with its age; it never claims to be live.

## Rollback

Delete `demo/`, `aktuari/recorded.py`, `tests/test_recorded.py` and config `proof.recorded`, and drop the `recordings`
argument from `Proof` and the `--recorded` flag from `aktuari layan`. Nothing else depends on them.
