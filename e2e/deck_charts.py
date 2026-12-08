"""The real charts and tables the deck shows: each is a screenshot of one element of a built site or the live site,
taken in Chromium at 1440 px wide, light colour scheme, 2x pixel density, so the deck carries the product's own drawing
rather than a redrawn copy.

    python e2e/deck_charts.py <site folder | https://live.site> <output folder>

Writes one PNG per entry in SHOTS and prints its size. Exit 1 when an element is missing or empty.
"""

from __future__ import annotations

import sys
from pathlib import Path

import runs
from playwright.sync_api import sync_playwright

# Keep the table's first three rows (the years the slide cites) and set it narrower, so its text stays legible once the
# deck scales the picture into half a slide.
TRIM_TABLE = """(el) => {
  el.querySelectorAll('tbody tr').forEach((tr, i) => { if (i >= 3) tr.remove(); });
  el.style.width = '640px';
}"""

# Keep one row per year (each January top 100), shift the kept rows up to close the gaps, show the year only at a
# larger size and shrink the drawing to fit, so the half-yearly chart becomes a landscape picture that stays legible.
TRIM_FATE = """(el) => {
  const top = 8, row = 22, font = 17;
  const labels = [...el.querySelectorAll('text.bars-label')];
  let kept = 0;
  labels.forEach((label, i) => {
    const group = label.nextElementSibling;
    if (!/^\\d{4}-01-01$/.test(label.textContent.trim())) { label.remove(); group.remove(); return; }
    const dy = (kept - i) * row;
    label.textContent = label.textContent.trim().slice(0, 4);
    label.setAttribute('transform', `translate(0 ${dy})`);
    group.setAttribute('transform', `translate(0 ${dy})`);
    kept += 1;
  });
  const bottom = top + kept * row;
  el.querySelectorAll('line.bars-grid').forEach((l) => l.setAttribute('y2', bottom));
  el.querySelectorAll('text.bars-tick').forEach((t) => t.setAttribute('y', bottom + font + 6));
  const box = el.viewBox.baseVal;
  el.setAttribute('viewBox', `0 0 ${box.width} ${bottom + font + 12}`);
  el.style.fontSize = font + 'px';
  el.style.width = '720px';
}"""

# (output file, page path, CSS selector of the element to capture, script run on the element first or None)
SHOTS = (
    ("deck-life-table.png", "/jadual-hayat/", "svg.life-wide", None),
    ("deck-chains.png", "/jadual-hayat/", "#l-chains ~ .scroll table.groups", TRIM_TABLE),
    ("deck-fate.png", "/nasib/", "svg.bars-wide", TRIM_FATE),
)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    server, base = runs.site(argv[0])
    failed = 0
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_context(
                viewport={"width": 1440, "height": 900}, device_scale_factor=2, color_scheme="light"
            ).new_page()
            for name, path, selector, prepare in SHOTS:
                page.goto(base + path, wait_until="networkidle")
                el = page.query_selector(selector)
                if el and prepare:
                    el.evaluate(prepare)
                box = el.bounding_box() if el else None
                if not box or box["width"] < 50 or box["height"] < 50:
                    print(f"FAIL {name}: {selector} missing or empty on {path}")
                    failed += 1
                    continue
                el.screenshot(path=str(out / name))
                print(f"ok   {name}: {path} {selector} {round(box['width'])}x{round(box['height'])} css px")
            browser.close()
    finally:
        if server:
            server.shutdown()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
