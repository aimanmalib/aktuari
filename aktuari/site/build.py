"""Static site builder: model JSON + locales + kandungan/ -> a folder of HTML, CSS, JS and fonts."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path
from string import Template

from aktuari import config, i18n, model
from aktuari.site import pages
from aktuari.site.fmt import Text, esc

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
LAYOUT = HERE / "templates" / "layout.html"
MARKER = ".aktuari-site"
LANG_STORAGE_KEY = "aktuari.lang"
PRELOAD_FONT = "fonts/source-serif-4-latin.woff2"
STYLESHEETS = ("base.css", "data.css")


class BuildError(RuntimeError):
    """The model is missing or malformed, or the output folder is not one this builder made."""


def load_model(path: Path) -> dict:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise BuildError(f"no model at {path}: run `aktuari kira` first, or build with --fixture") from exc
    except json.JSONDecodeError as exc:
        raise BuildError(f"model at {path} is not JSON: {exc}") from exc
    problems = model.check(document)
    if problems:
        raise BuildError(f"model at {path}: " + "; ".join(problems))
    return document


def asset_version(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def _nav(ctx: pages.Context, current: str) -> str:
    items = []
    for page in ctx.built:
        aria = ' aria-current="page"' if page == current else ""
        items.append(f'<li><a href="{ctx.href(page)}"{aria}>{ctx.t("nav." + page)}</a></li>')
    return "".join(items)


def _alternates(ctx: pages.Context, page: str, codes: list[str]) -> str:
    base = config.get(ctx.cfg, "site.url").rstrip("/")
    links = [f'<link rel="alternate" hreflang="{c}" href="{base}{ctx.href(page, c)}">' for c in codes]
    return "\n".join(links)


def _lang_redirect(ctx: pages.Context, page: str, codes: list[str]) -> str:
    """Send a reader who chose another language to the same page in that language, before first paint."""
    targets = json.dumps({c: ctx.href(page, c) for c in codes})
    key = json.dumps(LANG_STORAGE_KEY)
    return (
        f"try{{var l=localStorage.getItem({key}),a={targets};"
        f'if(l&&l!=="{ctx.code}"&&a[l])location.replace(a[l]+location.hash)}}catch(e){{}}'
    )


def render_page(ctx: pages.Context, page: str, codes: list[str], urls: dict[str, str]) -> str:
    t, cfg = ctx.t, ctx.cfg
    other = next(c for c in codes if c != ctx.code) if len(codes) > 1 else ctx.code
    title_key = "home.title" if page == "home" else f"{page}.title"
    site_name = config.get(cfg, "site.name")
    notice = ""
    if ctx.model["source"]["kind"] == "synthetic":
        n = f"{ctx.model['counts']['assets']:,}"
        notice = f'<aside class="notice" role="note"><p>{t("sample.notice", n=n)}</p></aside>'
    values = {
        "lang": ctx.code,
        "title": f"{t(title_key)} · {esc(site_name)}",
        "description": t("meta.description"),
        "alternates": _alternates(ctx, page, codes),
        "font_url": urls["font"],
        "stylesheets": urls["css"],
        "js_url": urls["js"],
        "lang_redirect": _lang_redirect(ctx, page, codes).replace("</", "<\\/"),
        "skip": t("skip"),
        "home_url": ctx.href("home"),
        "site_name": esc(site_name),
        "tagline": esc(config.get(cfg, "site.tagline")[ctx.code]),
        "nav_label": t("nav.label"),
        "nav": _nav(ctx, page),
        "other_url": ctx.href(page, other),
        "other_lang": other,
        "lang_label": t("lang.label"),
        "lang_switch": t("lang.switch"),
        "notice": notice,
        "page": page,
        "body": pages.PAGES[page](ctx),
        "attribution_url": esc(config.get(cfg, "site.attribution_url")),
        "attribution": t("footer.attribution"),
        "not_advice": t("footer.not_advice"),
        "snapshot": t("footer.snapshot", time=esc(ctx.model["snapshot_at"][:16].replace("T", " "))),
    }
    return Template(LAYOUT.read_text(encoding="utf-8")).substitute(values)


def _prepare_out(out: Path) -> Path:
    """A fresh staging folder next to `out`. Refuses to replace a non-empty folder this builder did not make."""
    if out.exists() and any(out.iterdir()) and not (out / MARKER).exists():
        raise BuildError(f"{out} is not empty and was not made by `aktuari bina`; refusing to replace it")
    staging = out.with_name(f".{out.name}.build-{os.getpid()}")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    return staging


def build(cfg: dict, document: dict, out: Path, root: Path = config.ROOT) -> list[Path]:
    """Write every page in every locale to `out` (replaced atomically). Returns the HTML files written."""
    staging = _prepare_out(out)
    try:
        shutil.copytree(STATIC, staging / "static")
        urls = {
            "css": "".join(
                f'<link rel="stylesheet" href="/static/{name}?v={asset_version(STATIC / name)}">'
                for name in STYLESHEETS
            ),
            "js": f"/static/site.js?v={asset_version(STATIC / 'site.js')}",
            "font": f"/static/{PRELOAD_FONT}",
        }
        codes = list(config.get(cfg, "site.locales"))
        built = tuple(pages.PAGES)
        written = []
        for code in codes:
            ctx = pages.Context(Text(code, i18n.load(code)), cfg, document, root, built)
            for page in built:
                target = staging / ctx.href(page).lstrip("/") / "index.html"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(render_page(ctx, page, codes, urls), encoding="utf-8")
                written.append(out / target.relative_to(staging))
        (staging / MARKER).write_text("built by aktuari bina\n", encoding="utf-8")
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    if out.exists():
        shutil.rmtree(out)
    staging.rename(out)
    return written
