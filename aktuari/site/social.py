"""Link previews and icons: Open Graph and Twitter card tags, robots.txt, the favicon and the SVG icon.

The preview image and favicon are committed files made by `tools/social_assets.py` from the live site and
`brand/logo.svg`; this module only points at them and copies the icons to where browsers look for them.
"""

from __future__ import annotations

import functools
import hashlib
import shutil
from pathlib import Path

from aktuari import config
from aktuari.site.context import NOT_FOUND
from aktuari.site.fmt import esc

ICON_TARGET = "static/icon.svg"
FAVICON_TARGET = "favicon.ico"
ROBOTS_TARGET = "robots.txt"


def head(ctx, title: str, description: str) -> str:
    """The <head> tags for one page: icons, Open Graph and the Twitter card."""
    cfg, t = ctx.cfg, ctx.t
    base = config.get(cfg, "site.url").rstrip("/")
    width, height = config.get(cfg, "social.image_size")
    name = config.get(cfg, "social.image")
    image = f"{base}/{name}?v={image_version(name)}"
    tags = [
        f'<link rel="icon" href="/{FAVICON_TARGET}" sizes="any">',
        f'<link rel="icon" href="/{ICON_TARGET}" type="image/svg+xml">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{esc(config.get(cfg, "site.name"))}">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{description}">',
        f'<meta property="og:url" content="{base}{ctx.here()}">',
        f'<meta property="og:locale" content="{t("meta.og_locale")}">',
        f'<meta property="og:image" content="{image}">',
        f'<meta property="og:image:width" content="{width}">',
        f'<meta property="og:image:height" content="{height}">',
        f'<meta property="og:image:alt" content="{t("meta.image_alt")}">',
        f'<meta name="twitter:card" content="{esc(config.get(cfg, "social.twitter_card"))}">',
        f'<meta name="twitter:title" content="{title}">',
        f'<meta name="twitter:description" content="{description}">',
        f'<meta name="twitter:image" content="{image}">',
        f'<meta name="twitter:image:alt" content="{t("meta.image_alt")}">',
    ]
    if ctx.page == NOT_FOUND:
        tags.append('<meta name="robots" content="noindex">')
    return "\n".join(tags)


@functools.lru_cache(maxsize=4)
def image_version(name: str) -> str:
    """A short hash of the preview image, so a new image gets a new URL past CDN and chat-app caches."""
    return hashlib.sha256((Path(__file__).resolve().parent / name).read_bytes()).hexdigest()[:12]


def copy_icons(cfg: dict, root: Path, staging: Path) -> None:
    """Put the favicon at the site root (browsers ask for /favicon.ico) and the SVG icon next to the stylesheets."""
    static = Path(__file__).resolve().parent
    shutil.copyfile(static / config.get(cfg, "social.favicon"), staging / FAVICON_TARGET)
    shutil.copyfile(root / config.get(cfg, "social.icon"), staging / ICON_TARGET)


def robots(cfg: dict) -> str:
    """robots.txt: the link-preview bots get their own group, so a later `User-agent: *` block cannot hide the
    preview card from them; everyone else may read the whole site."""
    lines = [f"User-agent: {bot}" for bot in config.get(cfg, "site.preview_bots")]
    lines += ["Allow: /", "", "User-agent: *", "Allow: /"]
    return "\n".join(lines) + "\n"


def write_robots(cfg: dict, staging: Path) -> None:
    (staging / ROBOTS_TARGET).write_text(robots(cfg), encoding="utf-8")
