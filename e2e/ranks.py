"""The rank chart of asset pages (ADR 0034), Chromium desktop and WebKit phones, in both languages.

    python e2e/ranks.py <site folder | https://live.site> <screenshot folder> <asset path> [<asset path> ...]

Asset paths are static pages (`/aset/1/`) or the client page (`/aset/?id=1513`). For each page and browser: the
visible rank chart has a drawn line, the highest-rank sentence is filled in, no horizontal overflow, no clipped text,
no console errors. The rank section is shot on its own. Exit 1 on any failure.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import runs
from playwright.sync_api import sync_playwright
from shots import CLIPPED_JS, slug

CHART_JS = """() => {
  const section = document.querySelector('section.rank-history');
  if (!section || section.hidden) return {section: false};
  const svg = [...section.querySelectorAll('svg.rank')].find(s => s.getBoundingClientRect().width > 0);
  const line = svg && svg.querySelector('path.rank-line');
  return {
    section: true,
    line: !!(line && line.getAttribute('d') && line.getBoundingClientRect().width > 0),
    facts: section.querySelector('[data-isi="rank-facts"]').textContent.trim(),
    exit: section.querySelector('[data-isi="rank-exit"]').textContent.trim(),
  };
}"""


def run(where: str, shots: Path, paths: list[str]) -> int:
    shots.mkdir(parents=True, exist_ok=True)
    server, base = runs.site(where)
    results = []
    with sync_playwright() as p:
        for name, engine, options in runs.engines(p):
            browser, page, errors = runs.open_page(engine, options)
            for path in [prefix + p for prefix in ("", "/ms") for p in paths]:
                page.goto(base + path, wait_until="networkidle")
                page.wait_for_timeout(800)
                width = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
                chart = page.evaluate(CHART_JS)
                result = {
                    "run": name,
                    "url": path,
                    "overflow": width[0] > width[1],
                    "clipped": page.evaluate(CLIPPED_JS),
                    **chart,
                    "console_errors": list(errors),
                }
                result["ok"] = bool(chart.get("line") and chart.get("facts"))
                errors.clear()
                if chart.get("section"):
                    page.locator("section.rank-history").screenshot(
                        path=str(shots / f"rank-{name}-{slug(path)}.png"), animations="disabled"
                    )
                results.append(result)
            browser.close()
    if server:
        server.shutdown()
    failed = [r for r in results if r["overflow"] or r["clipped"] or r["console_errors"] or not r["ok"]]
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    print(f"ranks: {len(results)} checks on {base}, {len(failed)} failed, screenshots in {shots}")
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("where", help="a built site folder, or the live site URL")
    parser.add_argument("shots", type=Path, help="folder for the screenshots")
    parser.add_argument("paths", nargs="+", help="asset page paths")
    args = parser.parse_args(argv)
    return run(args.where, args.shots, args.paths)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
