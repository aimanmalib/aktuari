"""What the page-level browser checks share: where the site is served from, the three browser runs, and a page that
records console errors."""

from __future__ import annotations

import sources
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
