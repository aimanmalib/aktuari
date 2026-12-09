"""What the page-level browser checks share: where the site is served from, the three browser runs, a page that
records console errors, and the loop and command line that run one check over pages in every run."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import sources
from playwright.sync_api import sync_playwright
from shots import serve


def site(where: str):
    """(server or None, base URL) for a built site folder (served locally) or the live site URL."""
    src = sources.source(where)
    server = serve(src.root) if isinstance(src, sources.Folder) else None
    return server, (f"http://127.0.0.1:{server.server_address[1]}" if server else src.base)


def engines(p) -> list[tuple]:
    """Chromium desktop, WebKit iPhone 13 and WebKit at 320 px: (run name, engine, context options)."""
    return [
        ("chromium-1440", p.chromium, {"viewport": {"width": 1440, "height": 900}}),
        ("webkit-iphone13", p.webkit, dict(p.devices["iPhone 13"])),
        ("webkit-320", p.webkit, {**p.devices["iPhone SE"], "viewport": {"width": 320, "height": 640}}),
    ]


def open_page(engine, options: dict):
    """(browser, page, errors): the errors list fills with console errors and uncaught page errors."""
    browser = engine.launch()
    page = browser.new_context(**options).new_page()
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    return browser, page, errors


def run_pages(where: str, shots: Path, paths: tuple[str, ...], check, label: str) -> int:
    """Open every path in the three browser runs, call check(page, path, run name, shots) -> dict with "ok", print one
    JSON line per check and a summary. Exit code 1 when a check fails or a page logs a console error."""
    shots.mkdir(parents=True, exist_ok=True)
    server, base = site(where)
    results = []
    with sync_playwright() as p:
        for name, engine, options in engines(p):
            browser, page, errors = open_page(engine, options)
            for path in paths:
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
    print(f"{label}: {len(results)} checks on {base}, {len(failed)} failed, screenshots in {shots}")
    return 1 if failed else 0


def main(argv: list[str], doc: str, check, paths: tuple[str, ...], label: str) -> int:
    """The command line every page check shares: <site folder | live URL> <screenshot folder>."""
    parser = argparse.ArgumentParser(description=doc.splitlines()[0])
    parser.add_argument("where", help="a built site folder, or the live site URL")
    parser.add_argument("shots", type=Path, help="folder for the screenshots")
    args = parser.parse_args(argv)
    return run_pages(args.where, args.shots, paths, check, label)
