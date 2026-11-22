"""Screenshots and layout checks of a built site, Chromium desktop and WebKit iPhone 13, every page in every language.

    python e2e/shots.py <site folder> <screenshot folder>

Serves the folder on a free local port, then for each page: no horizontal overflow (scrollWidth <= clientWidth), no
console errors, no clipped text (chart labels inside their SVG, captions and notes inside their clipping box, snapshot
dates on one line), and the chart readout answers the pointer wherever there is a readable curve. In each language it
also types a symbol that several assets share into the search page and follows the first result to its asset page.
Exit 1 on any failure.
"""

from __future__ import annotations

import functools
import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

FIXED = ["/", "/cari/", "/kohort/", "/nasib/", "/dapatan/", "/kaedah/", "/resit/", "/maklum-balas/"]
# Text that a clipping ancestor would cut: SVG labels against their <svg>, captions against the nearest box that
# hides or scrolls overflow. Row-header dates in the fate table must stay on one line. Hidden elements are skipped.
CLIPPED_JS = """() => {
  const seen = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 ? r : null; };
  const inside = (r, b) =>
    r.left >= b.left - 0.5 && r.right <= b.right + 0.5 && r.top >= b.top - 0.5 && r.bottom <= b.bottom + 0.5;
  const name = el => {
    const owner = el.closest("[id]");
    return (owner ? "#" + owner.id + " " : "") + el.tagName.toLowerCase() + ": " + el.textContent.trim().slice(0, 40);
  };
  const out = [];
  for (const text of document.querySelectorAll("svg text")) {
    const r = seen(text), svg = text.ownerSVGElement && seen(text.ownerSVGElement);
    if (r && svg && !inside(r, svg)) out.push("svg " + name(text));
  }
  for (const el of document.querySelectorAll("caption, figcaption, .caption")) {
    const r = seen(el);
    if (!r) continue;
    for (let box = el.parentElement; box && box !== document.body; box = box.parentElement) {
      if (getComputedStyle(box).overflowX === "visible") continue;
      if (!inside(r, box.getBoundingClientRect())) out.push("clip " + name(el));
      break;
    }
  }
  for (const th of document.querySelectorAll("table.fate th[scope=row]")) {
    const range = document.createRange(); range.selectNodeContents(th);
    if (new Set([...range.getClientRects()].map(r => Math.round(r.top))).size > 1) out.push("wrap " + name(th));
  }
  return out;
}"""
DARK = ["/", "/kohort/", "/nasib/", "/kaedah/", "/resit/"]
# A symbol several fixture assets share (tools/make_site_fixture.py SHARED_SYMBOL); with real data, a symbol like it.
SHARED_SYMBOL = "SAMPLE"


def index_rows(site: Path) -> list[list]:
    rows = {}
    for shard in sorted((site / "indeks").glob("*.json")):
        for row in json.loads(shard.read_text(encoding="utf-8"))["rows"]:
            rows[row[0]] = row
    return [rows[k] for k in sorted(rows)]


def asset_pages(site: Path) -> list[str]:
    """A search with results, one asset that shares its symbol, one active asset with similar assets, one untracked."""
    rows = index_rows(site)
    shared = next(r for r in rows if r[1] == SHARED_SYMBOL)
    active = next(
        r
        for r in rows
        if r[3] == "active" and 'class="peers"' in (site / "aset" / str(r[0]) / "index.html").read_text("utf-8")
    )
    untracked = next(r for r in rows if r[3] == "untracked")
    return [f"/cari/?q={SHARED_SYMBOL}"] + [f"/aset/{r[0]}/" for r in (shared, active, untracked)]


def pages(site: Path) -> list[str]:
    """The fixed pages plus one drawn group, one undrawn group and the first finding, in both languages."""
    groups = sorted(p for p in (site / "kohort").iterdir() if p.is_dir())
    drawn = [g for g in groups if 'class="km-line"' in (g / "index.html").read_text(encoding="utf-8")]
    undrawn = [g for g in groups if g not in drawn]
    findings = sorted(p for p in (site / "dapatan").iterdir() if p.is_dir())
    picked = [f"/kohort/{g.name}/" for g in (drawn[-1:] + undrawn[:1])] + [f"/dapatan/{f.name}/" for f in findings[:1]]
    english = FIXED + picked + asset_pages(site)
    return english + ["/ms" + path for path in english]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder: Path) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def slug(path: str) -> str:
    return path.replace("?q=", "-q-").strip("/").replace("/", "-") or "home"


def check_page(page, url: str, shot: Path, errors: list[str]) -> dict:
    page.goto(url, wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(1300)  # let the one reveal animation finish
    width = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    result = {"url": url, "scrollWidth": width[0], "clientWidth": width[1], "overflow": width[0] > width[1]}
    result["clipped"] = page.evaluate(CLIPPED_JS)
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


def search_flow(page, base: str, prefix: str) -> dict:
    """Type the shared symbol, expect several results, follow the first to its asset page."""
    page.goto(f"{base}{prefix}/cari/", wait_until="networkidle")
    page.locator(".search input").first.fill(SHARED_SYMBOL)
    result = {"url": f"{prefix}/cari/ type {SHARED_SYMBOL}", "results": 0, "landed": ""}
    try:
        page.wait_for_function("document.querySelectorAll('.results li').length > 1", timeout=8000)
        result["results"] = page.locator(".results li").count()
        page.locator(".results li a").first.click()
        page.wait_for_url(f"**{prefix}/aset/*/", timeout=8000)
        result["landed"] = page.url.removeprefix(base)
        result["symbol"] = page.locator("h1 .sym").inner_text()
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    result["search_ok"] = result["results"] > 1 and result.get("symbol") == SHARED_SYMBOL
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
            if not name.endswith("dark"):
                for prefix in ("", "/ms"):
                    result = search_flow(page, base, prefix)
                    result.update(run=name, overflow=False, clipped=[], console_errors=list(errors))
                    errors.clear()
                    results.append(result)
            browser.close()
    server.shutdown()
    failed = [
        r
        for r in results
        if r["overflow"]
        or r["clipped"]
        or r["console_errors"]
        or r.get("readout_changed") is False
        or r.get("search_ok") is False
    ]
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    print(f"shots: {len(results)} pages checked, {len(failed)} failed, screenshots in {shots}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1]), Path(sys.argv[2])))
