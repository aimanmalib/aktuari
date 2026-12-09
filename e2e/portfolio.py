"""The list check /semak/ (ADR 0048), Chromium desktop and WebKit phones, in both languages.

    python e2e/portfolio.py <site folder | https://live.site> <screenshot folder> <entry=id|-> [<entry=id|-> ...]

Each run types the entries into the form and checks one table line per entry: `entry=id` must link to the asset with
that CoinMarketCap id (`entry=id+`: and show a rate, ADR 0049), `entry=-` must be the "not found" line. Also: the
home hero links to the page, no horizontal overflow (page and table), no console errors, and the address keeps the
list (?q=), and every rate bar is the rate itself on its 0-100 % track (ADR 0050). The page is shot once per
browser and language, light theme, then the phone runs once more in the dark theme. Exit 1 on any failure.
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

LINES_JS = """() => [...document.querySelectorAll('.pf-table tbody tr')].map(tr => {
  const a = tr.querySelector('.pf-asset a.head');
  const v = tr.querySelector('.pf-rate .like-value'), t = tr.querySelector('.pf-rate .like-track');
  const i = t && t.querySelector('i');
  return {href: a ? a.getAttribute('href') : null, missing: tr.classList.contains('pf-missing'), text: tr.innerText,
    rated: !!tr.querySelector('.pf-rate .like-value'), value: v ? parseFloat(v.textContent) : null,
    bar: t && i ? 100 * i.getBoundingClientRect().width / t.getBoundingClientRect().width : null};
})"""
WIDTH_JS = "[document.documentElement.scrollWidth, document.documentElement.clientWidth]"


def check(page, base: str, prefix: str, wanted: list[tuple[str, int | None, bool]]) -> dict:
    result = {"url": f"{prefix}/semak/"}
    try:
        page.goto(f"{base}{prefix}/", wait_until="networkidle")
        result["home_link"] = page.locator(f'.hero .pf-link a[href="{prefix}/semak/"]').count() == 1
        page.goto(f"{base}{prefix}/semak/", wait_until="networkidle")
        page.locator("#pf-q").fill(", ".join(e for e, _, _ in wanted))
        page.locator("#portfolio button[type=submit]").click()
        rows = f"document.querySelectorAll('.pf-table tbody tr').length === {len(wanted)}"
        page.wait_for_function(rows, timeout=10000)
        lines = page.evaluate(LINES_JS)
        bad = []
        for (entry, asset_id, rated), line in zip(wanted, lines, strict=True):
            if asset_id is None:
                good = line["missing"]
            else:
                found = re.search(r"(?:/aset/(\d+)/|id=(\d+))$", line["href"] or "")
                good = bool(found) and int(next(g for g in found.groups() if g)) == asset_id
                good = good and (line["rated"] or not rated)
                if line["bar"] is not None:  # ADR 0050: bar = rate on a 0-100 % track (1.5 % sliver floor)
                    good = good and abs(line["bar"] - min(max(line["value"], 1.5), 100)) <= 1.0
            if not good:
                bad.append({"entry": entry, "line": line})
        result["wrong"] = bad
        result["bars"] = {
            e: round(line["bar"], 1) for (e, _, _), line in zip(wanted, lines, strict=True) if line["bar"] is not None
        }
        result["status"] = page.locator(".pf-said").inner_text()
        result["kept_in_address"] = "q=" in page.url
        width = page.evaluate(WIDTH_JS)
        result["overflow"] = width[0] > width[1]
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    result["ok"] = (
        result.get("home_link") is True
        and result.get("wrong") == []
        and result.get("kept_in_address") is True
        and result.get("overflow") is False
    )
    return result


def run(where: str, shots: Path, wanted: list[tuple[str, int | None, bool]]) -> int:
    shots.mkdir(parents=True, exist_ok=True)
    server, base = runs.site(where)
    results = []
    with sync_playwright() as p:
        for name, engine, options in runs.engines(p):
            for theme in ("light", "dark") if name != "chromium-1440" else ("light",):
                browser, page, errors = runs.open_page(engine, {**options, "color_scheme": theme})
                for prefix in ("", "/ms"):
                    result = {"run": f"{name}-{theme}", **check(page, base, prefix, wanted)}
                    result["console_errors"] = list(errors)
                    errors.clear()
                    results.append(result)
                    page.locator("#portfolio").screenshot(
                        path=str(shots / f"portfolio-{name}-{theme}-{slug(prefix or '/en')}.png"), animations="disabled"
                    )
                browser.close()
    if server:
        server.shutdown()
    failed = [r for r in results if r["console_errors"] or not r["ok"]]
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    print(f"portfolio: {len(results)} checks on {base}, {len(failed)} failed, screenshots in {shots}")
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("where", help="a built site folder, or the live site URL")
    parser.add_argument("shots", type=Path, help="folder for the screenshots")
    parser.add_argument("wanted", nargs="+", help="entry=id (entry=id+ must show a rate), or entry=- if not found")
    args = parser.parse_args(argv)
    pairs = (w.rsplit("=", 1) for w in args.wanted)
    wanted = [(e, None if i == "-" else int(i.rstrip("+")), i.endswith("+")) for e, i in pairs]
    return run(args.where, args.shots, wanted)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
