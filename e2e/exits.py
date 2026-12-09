"""The coins behind the first rank-band cell (ADR 0052) on `/jadual-hayat/`, Chromium desktop and WebKit phones, in
both languages.

    python e2e/exits.py <site folder | https://live.site> <screenshot folder>

For each language and browser: the closed disclosure `#top100-exits` opens on a tap of its summary, holds as many
table rows as the summary counts (or the capped number it says), at least one link to an asset page, and the page
gets no horizontal overflow, before or after opening. The opened list is shot on its own. Exit 1 on any failure.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import runs
from playwright.sync_api import sync_playwright
from shots import slug

LIST_JS = """() => {
  const box = document.getElementById('top100-exits');
  const root = document.documentElement;
  return {
    open: box.open,
    summary: box.querySelector('summary').textContent.trim(),
    rows: box.querySelectorAll('tbody tr').length,
    links: [...box.querySelectorAll('tbody a[href*="/aset/"]')].length,
    first: (box.querySelector('tbody tr th') || {}).textContent || '',
    overflow: root.scrollWidth > root.clientWidth,
  };
}"""


def check(page, path: str, name: str, shots: Path) -> dict:
    page.locator("#top100-exits").scroll_into_view_if_needed()
    closed = page.evaluate(LIST_JS)
    page.locator("#top100-exits > summary").click()
    page.wait_for_timeout(300)
    opened = page.evaluate(LIST_JS)
    counted = int(re.search(r"\d[\d,]*", opened["summary"]).group(0).replace(",", ""))
    capped = page.locator("#top100-exits > p").inner_text()
    ok = (
        not closed["open"]
        and opened["open"]
        and opened["links"] >= 1
        and (opened["rows"] == counted or str(opened["rows"]) in capped)
        and not closed["overflow"]
        and not opened["overflow"]
    )
    page.locator("#top100-exits").screenshot(path=str(shots / f"exits-{name}-{slug(path)}.png"), animations="disabled")
    return {"run": name, "url": path, **opened, "counted": counted, "ok": ok}


def run(where: str, shots: Path) -> int:
    shots.mkdir(parents=True, exist_ok=True)
    server, base = runs.site(where)
    results = []
    with sync_playwright() as p:
        for name, engine, options in runs.engines(p):
            browser, page, errors = runs.open_page(engine, options)
            for path in ("/jadual-hayat/", "/ms/jadual-hayat/"):
                page.goto(base + path, wait_until="networkidle")
                result = check(page, path, name, shots)
                result["console_errors"] = list(errors)
                errors.clear()
                results.append(result)
            browser.close()
    if server:
        server.shutdown()
    failed = [r for r in results if r["console_errors"] or not r["ok"]]
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    print(f"exits: {len(results)} checks on {base}, {len(failed)} failed, screenshots in {shots}")
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("where", help="a built site folder, or the live site URL")
    parser.add_argument("shots", type=Path, help="folder for the screenshots")
    args = parser.parse_args(argv)
    return run(args.where, args.shots)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
