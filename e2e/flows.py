"""Browser journeys that span pages: search, the remembered language choice, and the live CoinMarketCap call.

Each returns one result row with an `ok` field; `shots.py` prints the rows and fails the run when any is not ok.
"""

from __future__ import annotations

import json
import re

OVERFLOW_JS = "[document.documentElement.scrollWidth, document.documentElement.clientWidth]"


def search_flow(page, base: str, prefix: str, symbol: str) -> dict:
    """Type a symbol several assets share, expect several results, follow the first to its asset page."""
    page.goto(f"{base}{prefix}/cari/", wait_until="networkidle")
    page.locator(".search input").first.fill(symbol)
    result = {"url": f"{prefix}/cari/ type {symbol}", "results": 0, "landed": ""}
    try:
        page.wait_for_function("document.querySelectorAll('.results li').length > 1", timeout=8000)
        result["results"] = page.locator(".results li").count()
        result["href"] = page.locator(".results li a").first.get_attribute("href")
        page.locator(".results li a").first.click()
        # The static page of an asset that has one, else its client page (ADR 0030), which fills h1 by script.
        page.wait_for_url(re.compile(rf"{re.escape(prefix)}/aset/(\d+/|\?id=\d+)$"), timeout=8000)
        result["landed"] = page.url.removeprefix(base)
        page.wait_for_function("(document.querySelector('h1 .sym')?.textContent || '').length > 0", timeout=8000)
        result["symbol"] = page.locator("h1 .sym").inner_text()
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    result["ok"] = result["results"] > 1 and result.get("symbol") == symbol
    return result


def client_flow(page, base: str, prefix: str, query: str) -> dict:
    """Search for an asset without a static page, follow the untracked result to /aset/?id=, and read the filled-in
    page: its symbol, its year strip and no sideways overflow (ADR 0030)."""
    page.goto(f"{base}{prefix}/cari/", wait_until="networkidle")
    page.locator(".search input").first.fill(query)
    result = {"url": f"{prefix}/cari/ type {query} -> untracked", "landed": ""}
    try:
        page.wait_for_function("document.querySelector('.results li .status-untracked')", timeout=8000)
        # An asset whose name is exactly the query is listed first (BitConnect before BITCONNECT2.0).
        names = [n.strip().lower() for n in page.locator(".results li .name").all_inner_texts()]
        result["exact_first"] = query.lower() not in names or names[0] == query.lower()
        page.locator(".results li:has(.status-untracked) a").first.click()
        page.wait_for_url(f"**{prefix}/aset/?id=*", timeout=8000)
        page.wait_for_selector('[data-isi="body"]:not([hidden]) .year-line', timeout=8000)
        result["landed"] = page.url.removeprefix(base)
        result["symbol"] = page.locator("h1 .sym").inner_text()
        result["year_line"] = page.locator(".year-line").inner_text()
        result["status"] = page.locator('[data-isi="status"]').inner_text()
        width = page.evaluate(OVERFLOW_JS)
        result["overflow"] = width[0] > width[1]
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    result["ok"] = bool(result.get("year_line") and result.get("symbol") and result.get("exact_first"))
    result["ok"] = result["ok"] and not result.get("overflow")
    return result


def lang_flow(page, base: str, other_page: str) -> dict:
    """Choose Malay on the home page, open another English URL and land on its Malay page; then switch back."""
    result = {"url": f"language choice remembered via {other_page}", "steps": []}
    try:
        page.goto(base + "/", wait_until="networkidle")
        page.locator("a.lang[data-lang=ms]").click()
        page.wait_for_url(base + "/ms/", timeout=8000)
        page.goto(base + other_page, wait_until="networkidle")
        page.wait_for_url(base + "/ms" + other_page, timeout=8000)
        result["steps"].append(page.url.removeprefix(base))
        result["html_lang"] = page.evaluate("document.documentElement.lang")
        page.locator("a.lang[data-lang=en]").click()
        page.wait_for_url(base + other_page, timeout=8000)
        page.goto(base + "/ms/", wait_until="networkidle")
        page.wait_for_url(base + "/", timeout=8000)
        result["steps"].append(page.url.removeprefix(base))
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    result["ok"] = len(result["steps"]) == 2 and result.get("html_lang") == "ms"
    return result


# A served answer for a built folder (no server behind /api/bukti/): the shape server.py returns, with a full-length
# curl line, so the reply block is measured with the longest line it really shows.
FIXTURE_ANSWER = {
    "id": "1",
    "source": "live",
    "request": {
        "method": "GET",
        "endpoint": "/v2/cryptocurrency/quotes/latest",
        "params": {"id": "1"},
        "curl": 'curl -sS -H "X-CMC_PRO_API_KEY: $CMC_API_KEY" '
        "'https://pro-api.coinmarketcap.com/v2/cryptocurrency/quotes/latest?id=1'",
    },
    "receipt": {
        "fetched_at": "2026-12-06T00:00:00Z",
        "http_status": 200,
        "credit_count": 1,
        "error_code": 0,
        "error_message": None,
        "sha256": "0" * 64,
        "bytes": 1234,
    },
    "excerpt": {"id": 1, "name": "Bitcoin", "symbol": "BTC", "is_active": 1, "last_updated": "2026-12-06T00:00:00Z"},
}

# The reply block keeps to the reading column (the width of the paragraph above it) and never scrolls sideways.
REPLY_JS = """(() => {
  const out = document.querySelector('.proof-out');
  const text = out.closest('section').querySelector('p');
  return [out.scrollWidth, out.clientWidth, out.getBoundingClientRect().right, text.getBoundingClientRect().right];
})()"""


def proof_flow(page, base: str, path: str, require_live: bool, answer: dict | None = None) -> dict:
    """Press "Show the live CoinMarketCap call" and read what the server answered and what the page shows.

    With `require_live` the answer must be HTTP 200 with CoinMarketCap's reply; otherwise a clearly reported refusal
    (the page names the HTTP status) also passes, and the row says so. With `answer` the call is answered with that
    document instead of reaching a server (a built folder has none).
    """
    result = {"url": f"{path} proof button", "http": None}
    seen: list = []

    def relay(route):
        if answer is not None:
            seen.append((200, json.dumps(answer)))
            route.fulfill(status=200, json=answer)
            return
        # Pass the call through unchanged and keep its answer (reading a response body after the fact can hang).
        reply = route.fetch()
        seen.append((reply.status, reply.text()))
        route.fulfill(response=reply)

    try:
        page.goto(base + path, wait_until="networkidle")
        page.route("**/api/bukti/**", relay)
        button = page.locator(".proof-run")
        button.scroll_into_view_if_needed()
        button.click()
        page.wait_for_function("!document.querySelector('.proof-run').disabled", timeout=20000)
        result["http"], body = seen[0]
        doc = json.loads(body) if body.lstrip().startswith("{") else {}
        result["source"] = doc.get("source")
        result["reason"] = doc.get("reason")
        result["has_curl"] = "$CMC_API_KEY" in json.dumps(doc.get("request", {}))
        result["shown"] = page.locator(".proof-out").is_visible()
        result["status_text"] = page.locator(".proof-status").inner_text()
        width = page.evaluate(OVERFLOW_JS)
        result["overflow"] = width[0] > width[1]
        if result["shown"]:
            scroll, client, right, column = page.evaluate(REPLY_JS)
            result["reply_overflow"] = scroll > client or right > column + 1
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    finally:
        page.unroute("**/api/bukti/**")
    live = result["http"] == 200 and result.get("shown") and result.get("source") in ("live", "cached")
    told = result["http"] is not None and f"HTTP {result['http']}" in result.get("status_text", "")
    result["ok"] = bool(result.get("has_curl")) and not result.get("overflow") and not result.get("reply_overflow")
    result["ok"] = result["ok"] and (live or (told and not require_live))
    return result


# The opening screen at any width: the navigation is one row (no wrapped second block), the search field and its
# button sit wholly inside the first viewport, and the device frames start inside it, so the question and the
# product are seen without scrolling.
FIRST_SCREEN_JS = """(() => {
  const links = [...document.querySelectorAll('.nav li')].map(li => li.offsetTop);
  const stage = document.querySelector('.stage').getBoundingClientRect();
  const field = document.querySelector('.hero .finder input');
  const button = document.querySelector('.hero .finder button');
  const inside = el => el !== null && el.getBoundingClientRect().bottom <= window.innerHeight;
  return new Set(links).size === 1 && inside(field) && inside(button) && stage.top + 80 < window.innerHeight;
})()"""


def home_flow(page, base: str, prefix: str) -> dict:
    """The home page: two device frames with a loaded shot each, every question opened after scrolling without
    horizontal overflow, and the latest-snapshot block in its read, empty and failed states (?keadaan=)."""
    result = {"url": f"{prefix}/ home frames, questions, snapshot states", "states": {}}
    try:
        # Pin the language of this run, so the remembered choice does not redirect to the other home page.
        page.goto(f"{base}{prefix}/", wait_until="networkidle")
        page.evaluate(f"localStorage.setItem('aktuari.lang', {json.dumps(prefix.strip('/') or 'en')})")
        page.goto(f"{base}{prefix}/", wait_until="networkidle")
        result["lang"] = page.evaluate("document.documentElement.lang")
        result["frames"] = page.locator(".stage figure").count()
        result["shots_loaded"] = page.evaluate(
            "[...document.querySelectorAll('.stage .shot')].filter(i => i.offsetParent && i.naturalWidth > 0).length"
        )
        result["first_screen"] = page.evaluate(FIRST_SCREEN_JS)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.evaluate("document.querySelectorAll('.faq details').forEach(d => d.open = true)")
        result["questions"] = page.locator(".faq details[open]").count()
        width = page.evaluate(OVERFLOW_JS)
        result["overflow"] = width[0] > width[1]
        result["states"]["ada"] = page.locator("[data-hidup]").get_attribute("data-status")
        for state in ("kosong", "ralat"):
            page.goto(f"{base}{prefix}/?keadaan={state}", wait_until="networkidle")
            shown = page.locator(f'[data-keadaan="{state}"]').is_visible()
            result["states"][state] = page.locator("[data-hidup]").get_attribute("data-status") if shown else None
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    result["ok"] = (
        result.get("lang") == (prefix.strip("/") or "en")
        and result.get("frames") == 2
        and result.get("shots_loaded") == 2
        and result.get("first_screen") is True
        and result.get("questions", 0) >= 5
        and result.get("overflow") is False
        and result["states"] == {"ada": "ada", "kosong": "kosong", "ralat": "ralat"}
    )
    return result
