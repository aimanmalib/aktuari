"""Real screenshots of the site for the home page device frames, light and dark, as small WebP files.

    python e2e/frames.py <https://live.site | built site folder>

Reads `site.shots` in config/aktuari.json: the page shown in the phone (a WebKit phone, viewport only) and in the
browser (Chromium at a fixed viewport), the output width and the size limit. Each shot is scaled down and encoded as
WebP by Chromium's canvas, lowering the quality until the file fits `max_kb`. Writes <frame>-<theme>.webp into the
shots folder and prints one line per file. Exit 1 when a file cannot be made small enough.
"""

from __future__ import annotations

import base64
import sys
from pathlib import Path

import shots
import sources
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aktuari import config  # noqa: E402

THEMES = ("light", "dark")
QUALITIES = (0.82, 0.74, 0.66, 0.58, 0.5, 0.42, 0.34)
SETTLE_MS = 1500

ENCODE_JS = """async ([png, width, quality]) => {
  const img = new Image();
  img.src = "data:image/png;base64," + png;
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = Math.round(img.naturalHeight * width / img.naturalWidth);
  const g = canvas.getContext("2d");
  g.imageSmoothingQuality = "high";
  g.drawImage(img, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/webp", quality).split(",")[1];
}"""


def capture(engine, options: dict, url: str) -> bytes:
    browser = engine.launch()
    try:
        page = browser.new_context(**options).new_page()
        page.goto(url, wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(SETTLE_MS)
        return page.screenshot(animations="disabled")
    finally:
        browser.close()


def encode(encoder, png: bytes, width: int, max_bytes: int) -> tuple[bytes, float]:
    data = base64.b64encode(png).decode()
    for quality in QUALITIES:
        webp = base64.b64decode(encoder.evaluate(ENCODE_JS, [data, width, quality]))
        if len(webp) <= max_bytes:
            return webp, quality
    raise ValueError(f"cannot fit {max_bytes} bytes at quality {QUALITIES[-1]}")


def run(where: str) -> int:
    cfg = config.load()
    spec = config.get(cfg, "site.shots")
    out = ROOT / "aktuari" / "site" / spec["dir"]
    out.mkdir(parents=True, exist_ok=True)
    src = sources.source(where)
    server = shots.serve(src.root) if isinstance(src, sources.Folder) else None
    base = f"http://127.0.0.1:{server.server_address[1]}" if server else src.base
    failed = 0
    with sync_playwright() as p:
        encoder_browser = p.chromium.launch()
        encoder = encoder_browser.new_page()
        width, height = spec["browser"]["viewport"]
        frames = {
            "phone": (p.webkit, dict(p.devices[spec["phone"]["device"]])),
            "browser": (p.chromium, {"viewport": {"width": width, "height": height}}),
        }
        for frame, (engine, options) in frames.items():
            for theme in THEMES:
                png = capture(engine, {**options, "color_scheme": theme}, base + spec[frame]["path"])
                target = out / f"{frame}-{theme}.webp"
                try:
                    webp, quality = encode(encoder, png, spec[frame]["out_width"], spec["max_kb"] * 1024)
                except ValueError as exc:
                    print(f"{target.name}: {exc}")
                    failed += 1
                    continue
                target.write_bytes(webp)
                print(f"{target.name}: {len(webp) // 1024} KB, quality {quality}, from {spec[frame]['path']}")
        encoder_browser.close()
    if server:
        server.shutdown()
    return 1 if failed else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(run(sys.argv[1]))
