"""The "For judges" section of the home page (ADR 0053), Chromium desktop and WebKit phones, in both languages.

    python e2e/judges.py <site folder | https://live.site> <screenshot folder>

For each language and browser: `/#for-judges` exists, its row of links holds the deck PDF and every link opens in a
new tab, the numbered steps are there, and the page gets no horizontal overflow; no link is wider than the section.
The section is shot on its own. Exit 1 on any failure.
"""

from __future__ import annotations

import sys
from pathlib import Path

import runs
from shots import slug

SECTION_JS = """() => {
  const box = document.getElementById('for-judges');
  const root = document.documentElement;
  if (!box) return {found: false};
  const links = [...box.querySelectorAll('.judges a')];
  const right = box.getBoundingClientRect().right;
  return {
    found: true,
    title: box.querySelector('h2').textContent.trim(),
    steps: box.querySelectorAll('ol.path li').length,
    links: links.map(a => a.getAttribute('href')),
    new_tab: links.every(a => a.target === '_blank'),
    inside: links.every(a => a.getBoundingClientRect().right <= right + 1),
    overflow: root.scrollWidth > root.clientWidth,
  };
}"""


def check(page, path: str, name: str, shots: Path) -> dict:
    page.locator("#for-judges").scroll_into_view_if_needed()
    got = page.evaluate(SECTION_JS)
    ok = (
        got.get("found")
        and got["steps"] >= 1
        and any(h.endswith("/docs/deck.pdf") for h in got["links"])
        and got["new_tab"]
        and got["inside"]
        and not got["overflow"]
    )
    if got.get("found"):
        shot = shots / f"judges-{name}-{slug(path)}.png"
        page.locator("#for-judges").screenshot(path=str(shot), animations="disabled")
    return {"run": name, "url": path, **got, "ok": bool(ok)}


if __name__ == "__main__":
    sys.exit(runs.main(sys.argv[1:], __doc__, check, ("/", "/ms/"), "judges"))
