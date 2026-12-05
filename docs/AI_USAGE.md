# AI usage

This file says where AI tools were used to make Aktuari, and where they were not. The short version is in the
README's "AI disclosure" section.

## In the product: none

Aktuari uses no language model and no machine-learned model at run time. Every number on the site is computed by the
Python code in `aktuari/` (standard library only) from CoinMarketCap API responses, and each one links to the
receipts of the calls it came from. `tools/recompute.py` counts the published numbers again from the raw responses
without using the site code; the last run is in [`TEST-RESULTS.md`](TEST-RESULTS.md).

## In making it

| Part | Tool | What it did | What a person did |
|---|---|---|---|
| Code, tests, docs | Claude Code (Anthropic) | Wrote most of the code in `aktuari/`, `tools/`, `tests/`, `e2e/`, `deploy/` and most of the documentation, in small commits | Supplied the API key and the voice sample, registered for the event, and submits the entry. |
| Statistics check | none (lifelines, run once) | `tools/make_km_reference.py` compares the Kaplan–Meier and log-rank code with the lifelines package | — |
| Demo video narration | ElevenLabs | Speaks the script in a clone of my own voice | Recorded the voice sample the clone is made from, listens to the final cut before it is published |
| Demo video captions check | ElevenLabs speech-to-text | Transcribed the narration so the captions could be compared with the script | — |
| Demo video pictures | none | Screen captures of the live site, made with Playwright | — |
| Music | none | "Happy Beats / Business Moves Vol. 12" by Sascha Ende, CC BY 4.0, credited in [`NOTICE.md`](../NOTICE.md) | — |

No image in this repository or the video is AI-generated: the logo is a plain SVG letter mark (`brand/logo.svg`), and every
screenshot, including the link-preview image (`tools/social_assets.py`), is taken from the running site.

## What to check

- The claim "no model in the product": `pyproject.toml` lists no dependencies, and `aktuari/` imports only the
  Python standard library.
- The numbers: follow any number on the site to `/resit/` (receipts), or run `tools/recompute.py` on a snapshot.
