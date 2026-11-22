"""Screenshots and layout checks of a built site, Chromium desktop and WebKit iPhone 13, every page in every language.

    python e2e/shots.py <site folder> <screenshot folder>

Serves the folder on a free local port, then for each page: no horizontal overflow (scrollWidth <= clientWidth), no
console errors, and the chart readout answers the pointer wherever there is a readable curve. Exit 1 on any failure.
"""

from __future__ import annotations

import functools
import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

FIXED = ["/", "/kohort/", "/nasib/", "/dapatan/", "/kaedah/", "/resit/", "/maklum-balas/"]
DARK = ["/", "/kohort/", "/nasib/", "/kaedah/", "/resit/"]


def pages(site: Path) -> list[str]:
    """The fixed pages plus one drawn group, one undrawn group and the first finding, in both languages."""
    groups = sorted(p for p in (site / "kohort").iterdir() if p.is_dir())
    drawn = [g for g in groups if 'class="km-line"' in (g / "index.html").read_text(encoding="utf-8")]
    undrawn = [g for g in groups if g not in drawn]
    findings = sorted(p for p in (site / "dapatan").iterdir() if p.is_dir())
    picked = [f"/kohort/{g.name}/" for g in (drawn[-1:] + undrawn[:1])] + [f"/dapatan/{f.name}/" for f in findings[:1]]
    english = FIXED + picked
    return english + ["/ms" + path for path in english]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder: Path) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def slug(path: str) -> str:
    return path.strip("/").replace("/", "-") or "home"


def check_page(page, url: str, shot: Path, errors: list[str]) -> dict:
    page.goto(url, wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(1300)  # let the one reveal animation finish
    width = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    result = {"url": url, "scrollWidth": width[0], "clientWidth": width[1], "overflow": width[0] > width[1]}
    if page.locator(".plate .curve-data").count():
        svg = page.locator("svg.km:visible .km-hit").first
        svg.scroll_into_view_if_needed()
        box = svg.bounding_box()
        before = page.locator(".readout").inner_text()
        x, y = box["x"] + box["width"] * 0.3, box["y"] + box["height"] / 2
        if page.viewport_size["width"] < 600:
            page.touchscreen.tap(x, y)
        else:
            page.mouse.move(x, y)
        page.wait_for_timeout(100)
        after = page.locator(".readout").inner_text()
        result["readout"] = after
        result["readout_changed"] = after != before
    page.screenshot(path=str(shot), full_page=True, animations="disabled")
    result["console_errors"] = list(errors)
    errors.clear()
    return result


def run(site: Path, shots: Path) -> int:
    shots.mkdir(parents=True, exist_ok=True)
    server = serve(site)
    base = f"http://127.0.0.1:{server.server_address[1]}"
    results = []
    paths_all = pages(site)
    with sync_playwright() as p:
        runs = [
            ("chromium-1440", p.chromium, {"viewport": {"width": 1440, "height": 900}}),
            ("chromium-1440-dark", p.chromium, {"viewport": {"width": 1440, "height": 900}, "color_scheme": "dark"}),
            ("webkit-iphone13", p.webkit, dict(p.devices["iPhone 13"])),
            ("webkit-320", p.webkit, {**p.devices["iPhone SE"], "viewport": {"width": 320, "height": 640}}),
        ]
        for name, engine, options in runs:
            browser = engine.launch()
            context = browser.new_context(**options)
            page = context.new_page()
            errors: list[str] = []
            page.on("console", lambda m, e=errors: e.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda exc, e=errors: e.append(str(exc)))
            paths = paths_all if not name.endswith("dark") else DARK
            for path in paths:
                result = check_page(page, base + path, shots / f"{name}-{slug(path)}.png", errors)
                result["run"] = name
                results.append(result)
            browser.close()
    server.shutdown()
    failed = [r for r in results if r["overflow"] or r["console_errors"] or r.get("readout_changed") is False]
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    print(f"shots: {len(results)} pages checked, {len(failed)} failed, screenshots in {shots}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1]), Path(sys.argv[2])))
