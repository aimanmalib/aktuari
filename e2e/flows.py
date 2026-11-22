"""Browser journeys that span pages: search, the remembered language choice, and the live CoinMarketCap call.

Each returns one result row with an `ok` field; `shots.py` prints the rows and fails the run when any is not ok.
"""

from __future__ import annotations

import json

OVERFLOW_JS = "[document.documentElement.scrollWidth, document.documentElement.clientWidth]"


def search_flow(page, base: str, prefix: str, symbol: str) -> dict:
    """Type a symbol several assets share, expect several results, follow the first to its asset page."""
    page.goto(f"{base}{prefix}/cari/", wait_until="networkidle")
    page.locator(".search input").first.fill(symbol)
    result = {"url": f"{prefix}/cari/ type {symbol}", "results": 0, "landed": ""}
    try:
        page.wait_for_function("document.querySelectorAll('.results li').length > 1", timeout=8000)
        result["results"] = page.locator(".results li").count()
        page.locator(".results li a").first.click()
        page.wait_for_url(f"**{prefix}/aset/*/", timeout=8000)
        result["landed"] = page.url.removeprefix(base)
        result["symbol"] = page.locator("h1 .sym").inner_text()
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    result["ok"] = result["results"] > 1 and result.get("symbol") == symbol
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


def proof_flow(page, base: str, path: str, require_live: bool) -> dict:
    """Press "Show the live CoinMarketCap call" and read what the server answered and what the page shows.

    With `require_live` the answer must be HTTP 200 with CoinMarketCap's reply; otherwise a clearly reported refusal
    (the page names the HTTP status) also passes, and the row says so.
    """
    result = {"url": f"{path} proof button", "http": None}
    seen: list = []

    def relay(route):
        # Pass the call through unchanged and keep its answer (reading a response body after the fact can hang).
        answer = route.fetch()
        seen.append((answer.status, answer.text()))
        route.fulfill(response=answer)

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
    except Exception as exc:  # noqa: BLE001 - reported as a failed check, not a crash
        result["error"] = str(exc).splitlines()[0]
    finally:
        page.unroute("**/api/bukti/**")
    live = result["http"] == 200 and result.get("shown") and result.get("source") in ("live", "cached")
    told = result["http"] is not None and f"HTTP {result['http']}" in result.get("status_text", "")
    result["ok"] = bool(result.get("has_curl")) and not result.get("overflow") and (live or (told and not require_live))
    return result
