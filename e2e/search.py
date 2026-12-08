"""Search result order on /cari/, Chromium desktop and WebKit phones, in both languages.

    python e2e/search.py <site folder | https://live.site> <screenshot folder> <query=id> [<query=id> ...]

For each query: the first result links to the asset with that CoinMarketCap id, every result line shows either the
latest monthly rank or the id with its label (never a bare `#<id>`), no horizontal overflow, no console errors. The
result list is shot once per browser and language. Exit 1 on any failure.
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

LINES_JS = """() => [...document.querySelectorAll('.results li')].map(li => ({
  href: li.querySelector('a').getAttribute('href'),
  meta: li.querySelector('.meta').textContent,
}))"""


def check(page, base: str, prefix: str, query: str, wanted: int) -> dict:
    page.goto(f"{base}{prefix}/cari/", wait_until="networkidle")
    page.locator(".search input").first.fill(query)
    result = {"url": f"{prefix}/cari/ type {query}", "wanted": wanted}
    try:
        page.wait_for_function("document.querySelectorAll('.results li').length > 0", timeout=8000)
        lines = page.evaluate(LINES_JS)
        first = lines[0]
        result["first"] = first["href"]
        result["first_meta"] = first["meta"]
        found = re.search(r"(?:/aset/(\d+)/|id=(\d+))$", first["href"])
        result["first_id"] = int(next(g for g in found.groups() if g)) if found else None
        # A rank reads "#43 (2026-12)"; a bare "#<id>" at the end of the line is the old label.
        result["bare_id"] = [x["meta"] for x in lines if re.search(r"#\d+$", x["meta"].strip())]
        width = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
        result["overflow"] = width[0] > width[1]
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    result["ok"] = result.get("first_id") == wanted and not result.get("bare_id") and not result.get("overflow")
    return result


def run(where: str, shots: Path, wanted: dict[str, int]) -> int:
    shots.mkdir(parents=True, exist_ok=True)
    server, base = runs.site(where)
    results = []
    with sync_playwright() as p:
        for name, engine, options in runs.engines(p):
            browser, page, errors = runs.open_page(engine, options)
            for prefix in ("", "/ms"):
                for query, asset_id in wanted.items():
                    result = {"run": name, **check(page, base, prefix, query, asset_id), "console_errors": list(errors)}
                    errors.clear()
                    results.append(result)
                page.locator(".search").first.screenshot(
                    path=str(shots / f"search-{name}-{slug(prefix or '/en')}.png"), animations="disabled"
                )
            browser.close()
    if server:
        server.shutdown()
    failed = [r for r in results if r["console_errors"] or not r["ok"]]
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    print(f"search: {len(results)} checks on {base}, {len(failed)} failed, screenshots in {shots}")
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("where", help="a built site folder, or the live site URL")
    parser.add_argument("shots", type=Path, help="folder for the screenshots")
    parser.add_argument("wanted", nargs="+", help="query=id: the id the first result must link to")
    args = parser.parse_args(argv)
    wanted = {q: int(i) for q, i in (w.split("=", 1) for w in args.wanted)}
    return run(args.where, args.shots, wanted)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
