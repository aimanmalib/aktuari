"""Screenshots and layout checks of the site, Chromium desktop and WebKit phones, every checked page in both languages.

    python e2e/shots.py <site folder | https://live.site> <screenshot folder> [--require-live-proof] [--symbol S]

A folder is served on a free local port; a URL is checked as it is. For each page: no horizontal overflow
(scrollWidth <= clientWidth), no console errors, no clipped text (chart labels inside their SVG, captions and notes
inside their clipping box, snapshot dates on one line). Then the journeys in `flows.py`: search by a shared symbol in
each language, the remembered language choice, the home page frames, questions and snapshot states, and (live URL
only) the "Show the live CoinMarketCap call" button.
Exit 1 on any failure.
"""

from __future__ import annotations

import argparse
import functools
import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import flows
import sources
from playwright.sync_api import sync_playwright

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
# A symbol several fixture assets share (tools/make_site_fixture.py SHARED_SYMBOL); with real data, a symbol like it.
SHARED_SYMBOL = "SAMPLE"
SHOT_TIMEOUT_MS = 120_000
SHOT_MAX_HEIGHT = 8_000
# The page the language check opens after choosing Malay on the home page.
LANG_CHECK_PAGE = "/kaedah/"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder: Path) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def slug(path: str) -> str:
    return path.replace("?q=", "-q-").replace("?id=", "-id-").strip("/").replace("/", "-") or "home"


def check_page(page, url: str, shot: Path, errors: list[str]) -> dict:
    page.goto(url, wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(1300)  # let the one reveal animation finish
    width = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
    result = {"url": url, "scrollWidth": width[0], "clientWidth": width[1], "overflow": width[0] > width[1]}
    result["clipped"] = page.evaluate(CLIPPED_JS)
    # The receipts page lists every call (hundreds of rows). A full-page shot taller than the browser can paint in one
    # piece stalls, so a tall page is shot down to SHOT_MAX_HEIGHT; the checks above still cover the whole page.
    height = page.evaluate("document.documentElement.scrollHeight")
    clip = None
    if height > SHOT_MAX_HEIGHT:
        clip = {"x": 0, "y": 0, "width": page.viewport_size["width"], "height": SHOT_MAX_HEIGHT}
        result["shot_height"] = f"{SHOT_MAX_HEIGHT} of {height}"
    page.screenshot(path=str(shot), full_page=True, clip=clip, animations="disabled", timeout=SHOT_TIMEOUT_MS)
    result["console_errors"] = list(errors)
    errors.clear()
    return result


def run(
    where: str, shots: Path, require_live_proof: bool = False, symbol: str = SHARED_SYMBOL, untracked: str = ""
) -> int:
    shots.mkdir(parents=True, exist_ok=True)
    src = sources.source(where)
    server = serve(src.root) if isinstance(src, sources.Folder) else None
    base = f"http://127.0.0.1:{server.server_address[1]}" if server else src.base
    paths_all = sources.pages(src, symbol)
    proof_page = next(p for p in paths_all if p.startswith("/aset/"))
    untracked_row = sources.untracked_row(sources.index_rows(src))
    untracked = untracked or untracked_row[1]
    untracked_id = untracked_row[0]
    results = []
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
            dark = name.endswith("dark")
            for path in sources.DARK if dark else paths_all:
                result = check_page(page, base + path, shots / f"{name}-{slug(path)}.png", errors)
                result["run"] = name
                results.append(result)
            if not dark:
                journeys = [functools.partial(flows.search_flow, page, base, prefix, symbol) for prefix in ("", "/ms")]
                journeys += [functools.partial(flows.client_flow, page, base, p, untracked) for p in ("", "/ms")]
                journeys.append(functools.partial(flows.lang_flow, page, base, LANG_CHECK_PAGE))
                journeys += [functools.partial(flows.home_flow, page, base, prefix) for prefix in ("", "/ms")]
                # Both asset pages carry the live call: the static page and the client page (/aset/?id=).
                answer = flows.FIXTURE_ANSWER if server else None
                for where_to in (proof_page, f"/aset/?id={untracked_id}"):
                    journeys.append(
                        functools.partial(flows.proof_flow, page, base, where_to, require_live_proof, answer)
                    )
                for journey in journeys:
                    result = journey()
                    # A refused proof call is logged by the browser as a failed resource; the row reports the status.
                    proof = result["url"].endswith("proof button")
                    result.update(run=name, console_errors=[e for e in errors if not (proof and "status of" in e)])
                    errors.clear()
                    results.append(result)
                    if proof:
                        page.screenshot(
                            path=str(shots / f"{name}-proof-{slug(result['url'].split()[0])}.png"),
                            full_page=True,
                            animations="disabled",
                        )
            browser.close()
    if server:
        server.shutdown()
    failed = [
        r for r in results if r.get("overflow") or r.get("clipped") or r["console_errors"] or r.get("ok") is False
    ]
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    print(f"shots: {len(results)} checks on {base}, {len(failed)} failed, screenshots in {shots}")
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("where", help="a built site folder, or the live site URL")
    parser.add_argument("shots", type=Path, help="folder for the screenshots")
    parser.add_argument("--require-live-proof", action="store_true", help="the proof button must get HTTP 200")
    parser.add_argument("--symbol", default=SHARED_SYMBOL, help="a symbol several assets share (real data: PEPE)")
    parser.add_argument(
        "--untracked", default="", help="a search that finds an untracked asset (real data: bitconnect)"
    )
    args = parser.parse_args(argv)
    return run(args.where, args.shots, args.require_live_proof, args.symbol, args.untracked)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
