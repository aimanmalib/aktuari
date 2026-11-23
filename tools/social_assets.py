"""Make the link-preview image and the favicon from the real site and the committed logo.

The preview image is a screenshot of the site's home page at the Open Graph size (config `social.image_size`), so a
shared link shows the product as it is, not a drawing of it. The favicon packs PNG renders of `brand/logo.svg` at
the sizes in config `social.favicon_sizes` into one `.ico` file (PNG entries, which every current browser reads).

    uv run --frozen python tools/social_assets.py [--url https://aktuari.sasateguh.com]

Writes the two paths named by config `social.image` and `social.favicon` under `aktuari/site/`.
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aktuari import config  # noqa: E402

SITE = ROOT / "aktuari" / "site"


def png_size(data: bytes) -> tuple[int, int]:
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("not a PNG")
    return struct.unpack(">II", data[16:24])


def ico_from_pngs(pngs: list[bytes]) -> bytes:
    """An ICO file holding each PNG as one image (ICONDIR, one ICONDIRENTRY each, then the PNG bytes)."""
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = len(header) + 16 * len(pngs)
    entries, bodies = b"", b""
    for data in pngs:
        width, height = png_size(data)
        if width > 256 or height > 256:
            raise ValueError(f"an icon image is at most 256 px, not {width}x{height}")
        entries += struct.pack("<BBBBHHII", width % 256, height % 256, 0, 0, 1, 32, len(data), offset)
        bodies += data
        offset += len(data)
    return header + entries + bodies


def main(argv: list[str]) -> int:
    cfg = config.load()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default=config.get(cfg, "site.url"), help="site to photograph for the preview")
    args = parser.parse_args(argv)
    from playwright.sync_api import sync_playwright

    width, height = config.get(cfg, "social.image_size")
    svg = (ROOT / config.get(cfg, "social.icon")).read_text(encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height}, color_scheme="light")
        page.goto(args.url.rstrip("/") + "/", wait_until="networkidle")
        preview = page.screenshot(type="png")
        renders = []
        for size in config.get(cfg, "social.favicon_sizes"):
            icon = browser.new_page(viewport={"width": size, "height": size})
            body = svg.replace('width="512" height="512"', f'width="{size}" height="{size}"')
            icon.set_content(f'<html><body style="margin:0;background:transparent">{body}</body></html>')
            renders.append(icon.screenshot(type="png", omit_background=True))
        browser.close()
    (SITE / config.get(cfg, "social.image")).write_bytes(preview)
    (SITE / config.get(cfg, "social.favicon")).write_bytes(ico_from_pngs(renders))
    print(f"preview {width}x{height} {len(preview):,} B; favicon {len(renders)} sizes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
