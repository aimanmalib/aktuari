"""The home page first screen (R7): the headline, the question, the search, the examples and the "Coins like this one"
card must all fit in the first screen on a 1440 x 900 desktop and on an iPhone 13, in both languages.

    python e2e/hero.py <site folder | https://live.site> <screenshot folder> [--lines-desktop 3] [--lines-phone 5]

For each run and language it reports the headline line count (height / line height), the bottom of the search, the
examples row and the card against the viewport height, and page overflow; WebKit at 320 px is reported but only held to
"no overflow". The first screen is shot per run and language. Exit 1 on any failure.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import runs
from playwright.sync_api import sync_playwright

LANGS = ("", "/ms")
MEASURE_JS = """() => {
  const q = (s) => document.querySelector(s);
  const h1 = q('.hero h1');
  const lh = parseFloat(getComputedStyle(h1).lineHeight);
  const bottom = (s) => { const el = q(s); return el ? Math.round(el.getBoundingClientRect().bottom) : null; };
  const root = document.documentElement;
  return {
    lines: Math.round(h1.getBoundingClientRect().height / lh),
    font: getComputedStyle(h1).fontSize,
    search: bottom('.hero .finder'), examples: bottom('.hero .examples'), card: bottom('#coins-like-this'),
    height: innerHeight, page: [root.scrollWidth, root.clientWidth],
  };
}"""


def measure(page, base: str, prefix: str) -> dict:
    page.goto(f"{base}{prefix}/", wait_until="networkidle")
    return page.evaluate(MEASURE_JS)


def failures(run: str, m: dict, limits: dict) -> list[str]:
    out = []
    if m["page"][0] > m["page"][1]:
        out.append(f"page overflows {m['page']}")
    if run not in limits:
        return out
    if m["lines"] > limits[run]:
        out.append(f"headline is {m['lines']} lines (max {limits[run]})")
    for part in ("search", "examples", "card"):
        if m[part] is None or m[part] > m["height"]:
            out.append(f"{part} ends at {m[part]} px, below the first screen ({m['height']} px)")
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("where")
    ap.add_argument("shots", type=Path)
    ap.add_argument("--lines-desktop", type=int, default=3)
    ap.add_argument("--lines-phone", type=int, default=5)
    args = ap.parse_args(argv)
    args.shots.mkdir(parents=True, exist_ok=True)
    limits = {"chromium-1440": args.lines_desktop, "webkit-iphone13": args.lines_phone}
    server, base = runs.site(args.where)
    bad = 0
    try:
        with sync_playwright() as p:
            for run, engine, options in runs.engines(p):
                browser, page, errors = runs.open_page(engine, options)
                for prefix in LANGS:
                    m = measure(page, base, prefix)
                    fails = failures(run, m, limits) + [f"console: {e}" for e in errors]
                    errors.clear()
                    page.screenshot(path=str(args.shots / f"hero-{run}-{prefix.strip('/') or 'en'}.png"))
                    print(json.dumps({"run": run, "lang": prefix or "/", **m, "fail": fails}))
                    bad += bool(fails)
                browser.close()
    finally:
        if server:
            server.shutdown()
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
