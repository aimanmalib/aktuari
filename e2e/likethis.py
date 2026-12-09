"""The "Coins like this one" card (ADR 0041) in Chromium desktop and WebKit phones, in both languages.

    python e2e/likethis.py <site folder | https://live.site> <screenshot folder> <path> [<path> ...]

For each path (an asset page, `/aset/?id=<id>` or `/`): the card `#coins-like-this` is shown and says it is not a
forecast in the page's language, has a rate or a reason, with a rate on an asset page shows the 12-months-later bar
(ADR 0051) whose parts fill its track, nothing overflows the page or the card, and there are no console errors. On
asset pages the card must start inside the first screen; on the home page its position is only reported (the hero
layout is measured separately). The first screen and the card are shot per browser and language.
Exit 1 on any failure.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import runs
from playwright.sync_api import sync_playwright
from shots import slug

NOTE = {"": "not a forecast", "/ms": "bukan ramalan"}
MEASURE_JS = """() => {
  const card = document.getElementById('coins-like-this');
  const box = card.getBoundingClientRect();
  const root = document.documentElement;
  return {
    top: Math.round(box.top), bottom: Math.round(box.bottom), height: innerHeight,
    page: [root.scrollWidth, root.clientWidth], card: [card.scrollWidth, card.clientWidth],
    rate: card.querySelector('.like-num') ? card.querySelector('.like-num').textContent.trim() : '',
    why: (card.querySelector('.like-why') || {textContent: ''}).textContent.trim(),
    text: card.textContent.replace(/\\s+/g, ' '),
    outcomes: (() => {
      const box = card.querySelector('.like-outcomes:not([hidden])');
      if (!box) return null;
      const bar = box.querySelector('.out-bar');
      const parts = [...bar.children].reduce((sum, i) => sum + i.getBoundingClientRect().width, 0);
      return {keys: box.querySelectorAll('.out-key li').length,
              fill: Math.round(parts / bar.getBoundingClientRect().width * 100),
              wide: box.scrollWidth > box.clientWidth};
    })(),
  };
}"""


def check(page, base: str, prefix: str, path: str) -> dict:
    page.goto(f"{base}{prefix}{path}", wait_until="networkidle")
    result = {"url": f"{prefix}{path}"}
    try:
        page.wait_for_selector("#coins-like-this:not([hidden])", state="visible", timeout=8000)
        page.wait_for_function(
            "(() => { const c = document.getElementById('coins-like-this');"
            " const n = c.querySelector('.like-num'); const w = c.querySelector('.like-why');"
            " return (n && n.textContent.trim()) || (w && w.textContent.trim()); })()",
            timeout=8000,
        )
        m = page.evaluate(MEASURE_JS)
        result.update(rate=m["rate"], why=m["why"][:90], top=m["top"], bottom=m["bottom"], viewport=m["height"])
        result["note"] = NOTE[prefix] in m["text"]
        result["overflow"] = m["page"][0] > m["page"][1] or m["card"][0] > m["card"][1]
        result["first_screen"] = m["top"] < m["height"]
        # ADR 0051: a card with a rate also shows where its cell was 12 months later, the parts filling the track.
        out = m["outcomes"]
        result["outcomes"] = out
        whole = bool(out and out["keys"] >= 3 and 98 <= out["fill"] <= 101 and not out["wide"])
        result["outcomes_ok"] = whole or not m["rate"] or not path.startswith("/aset")
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    need_first = path.startswith("/aset")
    result["ok"] = (
        "error" not in result
        and result["note"]
        and not result["overflow"]
        and result["outcomes_ok"]
        and (result["first_screen"] or not need_first)
    )
    return result


def run(where: str, shots: Path, paths: list[str]) -> int:
    shots.mkdir(parents=True, exist_ok=True)
    server, base = runs.site(where)
    results = []
    with sync_playwright() as p:
        for name, engine, options in runs.engines(p):
            browser, page, errors = runs.open_page(engine, options)
            for prefix in ("", "/ms"):
                for path in paths:
                    result = {"run": name, **check(page, base, prefix, path), "console_errors": list(errors)}
                    errors.clear()
                    results.append(result)
                    if "error" not in result:
                        stem = f"like-{name}-{slug(prefix or '/en')}-{slug(path)}"
                        page.screenshot(path=str(shots / f"{stem}-screen.png"), animations="disabled")
                        page.locator("#coins-like-this").screenshot(
                            path=str(shots / f"{stem}-card.png"), animations="disabled"
                        )
            browser.close()
    if server:
        server.shutdown()
    failed = [r for r in results if r["console_errors"] or not r["ok"]]
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    print(f"likethis: {len(results)} checks on {base}, {len(failed)} failed, screenshots in {shots}")
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("where", help="a built site folder, or the live site URL")
    parser.add_argument("shots", type=Path, help="folder for the screenshots")
    parser.add_argument("paths", nargs="+", help="pages to check, such as /aset/24478/ or /aset/?id=9 or /")
    args = parser.parse_args(argv)
    return run(args.where, args.shots, args.paths)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
