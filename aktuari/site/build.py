"""Static site builder: model JSON + locales + kandungan/ -> a folder of HTML, CSS, JS and fonts."""

from __future__ import annotations

import dataclasses
import functools
import hashlib
import json
import os
import shutil
from pathlib import Path
from string import Template

from aktuari import catalogue, config, i18n, model
from aktuari.site import downloads, pages, pages_home, pages_lifetable, search_index, social
from aktuari.site.context import DOWNLOADS, NAV, NOT_FOUND, PARENT
from aktuari.site.fmt import Text, esc

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
LAYOUT = HERE / "templates" / "layout.html"
MARKER = ".aktuari-site"
LANG_STORAGE_KEY = "aktuari.lang"
THEME_STORAGE_KEY = "aktuari.tema"
PRELOAD_FONT = "fonts/figtree-latin.woff2"
# token.css (generated from the design tokens) first, so every later sheet reads its variables.
STYLESHEETS = (
    "token.css",
    "kit.css",
    "base.css",
    "data.css",
    "groups.css",
    "share.css",
    "assets.css",
    "home.css",
    "bands.css",
    "life.css",
    "portfolio.css",
)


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


def load_catalogue(path: Path) -> dict:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise BuildError(f"no asset catalogue at {path}: run `aktuari kira` first, or build with --fixture") from exc
    except json.JSONDecodeError as exc:
        raise BuildError(f"asset catalogue at {path} is not JSON: {exc}") from exc
    problems = catalogue.check(document)
    if problems:
        raise BuildError(f"asset catalogue at {path}: " + "; ".join(problems))
    return document


def load_life(path: Path) -> dict | None:
    """The life table (ADR 0031), or None when `aktuari kira` has not written one; refuses a table that fails its
    own checks."""
    from aktuari import lifetable, rank_history

    if not path.exists():
        return None
    document = lifetable.read(path)
    problems = ["not JSON"] if document is None else lifetable.check(document) + rank_history.check(document)
    if problems:
        raise BuildError(f"life table at {path}: " + "; ".join(problems))
    return document


def asset_version(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def _nav(ctx: pages.Context, current: str) -> str:
    items = []
    current = PARENT.get(current, current)
    for page in NAV:
        if page not in ctx.built:
            continue
        aria = ' aria-current="page"' if page == current else ""
        items.append(f'<li><a href="{ctx.href(page)}"{aria}>{ctx.t("nav." + page)}</a></li>')
    return "".join(items)


def _alternates(ctx: pages.Context, codes: list[str]) -> str:
    base = config.get(ctx.cfg, "site.url").rstrip("/")
    links = [f'<link rel="alternate" hreflang="{c}" href="{base}{ctx.here(c)}">' for c in codes]
    return "\n".join(links)


def _lang_redirect(ctx: pages.Context, codes: list[str]) -> str:
    """Send a reader who chose another language to the same page in that language, before first paint."""
    targets = json.dumps({c: ctx.here(c) for c in codes})
    key = json.dumps(LANG_STORAGE_KEY)
    return (
        f"try{{var l=localStorage.getItem({key}),a={targets};"
        f'if(l&&l!=="{ctx.code}"&&a[l])location.replace(a[l]+location.search+location.hash)}}catch(e){{}}'
    )


def _theme_init() -> str:
    """Apply the reader's saved theme to <html> before first paint; no saved choice = follow the system."""
    key = json.dumps(THEME_STORAGE_KEY)
    return (
        f"try{{var m=localStorage.getItem({key});"
        'if(m==="gelap"||m==="terang")document.documentElement.dataset.tema=m}catch(e){}'
    )


def render_page(ctx: pages.Context, codes: list[str], urls: dict[str, str]) -> str:
    t, cfg, page = ctx.t, ctx.cfg, ctx.page
    other = next(c for c in codes if c != ctx.code) if len(codes) > 1 else ctx.code
    site_name = config.get(cfg, "site.name")
    notice = ""
    if ctx.model["source"]["kind"] == "synthetic":
        n = f"{ctx.model['counts']['assets']:,}"
        notice = f'<aside class="notice" role="note"><p>{t("sample.notice", n=n)}</p></aside>'
    title = f"{pages.title(ctx)} · {esc(site_name)}"
    # The not-found page is sent for addresses that do not exist: it must not move the reader to another address
    # (its language twin is a real file, so that would answer 200), and its language link leads to the home page.
    lost = page == NOT_FOUND
    values = {
        "lang": ctx.code,
        "title": title,
        "description": t("meta.description"),
        "social": social.head(ctx, title, t("meta.description")),
        "alternates": "" if lost else _alternates(ctx, codes),
        "font_url": urls["font"],
        "stylesheets": urls["css"],
        "js_url": urls["js"],
        "theme_init": _theme_init() + ";",
        "lang_redirect": "" if lost else _lang_redirect(ctx, codes).replace("</", "<\\/"),
        "skip": t("skip"),
        "home_url": ctx.href("home"),
        "site_name": esc(site_name),
        "nav_label": t("nav.label"),
        "nav": _nav(ctx, page),
        "other_url": ctx.href("home", other) if lost else ctx.here(other),
        "other_lang": other,
        "lang_label": t("lang.label"),
        "lang_switch": t("lang.switch"),
        "theme_to_dark": t("theme.to_dark"),
        "theme_to_light": t("theme.to_light"),
        "theme_key": THEME_STORAGE_KEY,
        "notice": notice,
        "page": page,
        "body": pages.PAGES[page](ctx),
        "attribution_url": esc(config.get(cfg, "site.attribution_url")),
        "attribution": t("footer.attribution"),
        "not_advice": t("footer.not_advice"),
        "snapshot": t("footer.snapshot", time=esc(ctx.model["snapshot_at"][:16].replace("T", " "))),
    }
    return _layout().substitute(values)


@functools.cache
def _layout() -> Template:
    return Template(LAYOUT.read_text(encoding="utf-8"))


def _prepare_out(out: Path) -> Path:
    """A fresh staging folder next to `out`. Refuses to replace a non-empty folder this builder did not make."""
    if out.exists() and any(out.iterdir()) and not (out / MARKER).exists():
        raise BuildError(f"{out} is not empty and was not made by `aktuari bina`; refusing to replace it")
    staging = out.with_name(f".{out.name}.build-{os.getpid()}")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    return staging


def build(
    cfg: dict,
    document: dict,
    out: Path,
    root: Path = config.ROOT,
    assets_document: dict | None = None,
    life_document: dict | None = None,
) -> list[Path]:
    """Write every page in every locale to `out` (replaced atomically). Returns the HTML files written. Without an
    asset catalogue the site has no asset pages and its search page says the index is not built yet. Without a life
    table (or with `life_table.enabled` false) there is no life table page and no ranking line on asset pages."""
    staging = _prepare_out(out)
    try:
        assets = catalogue.Assets(assets_document, cfg) if assets_document is not None else None
        life = None
        if life_document is not None and config.get(cfg, "life_table.enabled"):
            life = pages_lifetable.Life(life_document, cfg)
        index = search_index.render(assets, life) if assets else {}
        search_index.write(index, staging / config.get(cfg, "search.index_dir"))
        shutil.copytree(STATIC, staging / "static")
        social.copy_icons(cfg, root, staging)
        social.write_robots(cfg, staging)
        urls = {
            "css": "".join(
                f'<link rel="stylesheet" href="/static/{name}?v={asset_version(STATIC / name)}">'
                for name in STYLESHEETS
            ),
            "js": f"/static/site.js?v={asset_version(STATIC / 'site.js')}",
            "font": f"/static/{PRELOAD_FONT}",
        }
        codes = list(config.get(cfg, "site.locales"))
        built = tuple(
            p
            for p in pages.PAGES
            if (p != "lifetable" or life is not None)
            and (p != "portfolio" or (life is not None and assets is not None))
        )
        written = []
        for code in codes:
            base = pages.Context(
                Text(code, i18n.load(code)),
                cfg,
                document,
                root,
                built,
                assets=assets,
                index_version=search_index.version(index),
                life=life,
            )
            for page, slug in pages.instances(document, assets, life):
                ctx = dataclasses.replace(base, page=page, slug=slug)
                target = staging / ctx.here().lstrip("/") / "index.html"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(render_page(ctx, codes, urls), encoding="utf-8")
                written.append(out / target.relative_to(staging))
        (staging / DOWNLOADS).mkdir(parents=True, exist_ok=True)
        for name, text in downloads.files(document, life.doc if life is not None else None).items():
            (staging / DOWNLOADS / name).write_text(text, encoding="utf-8")
        summary = json.dumps(pages_home.summary(document), ensure_ascii=False)
        (staging / DOWNLOADS / pages_home.SUMMARY).write_text(summary + "\n", encoding="utf-8")
        (staging / MARKER).write_text("built by aktuari bina\n", encoding="utf-8")
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    if out.exists():
        shutil.rmtree(out)
    staging.rename(out)
    return written
