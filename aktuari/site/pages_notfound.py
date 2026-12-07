"""The page `aktuari layan` sends with status 404 for an address that has no file (one copy per locale).

It keeps the site's layout, says which snapshot the site shows, and offers the search box and the main pages, so a
mistyped or stale link still leads somewhere. Search engines are told not to index it (`social.head`).
"""

from __future__ import annotations

from aktuari.site import pages_assets
from aktuari.site.context import Context
from aktuari.site.fmt import esc

# The pages linked under the search box, in order; a page the build left out (the life table when it is off) is skipped.
LINKS = ("home", "lifetable", "search", "method")


def snapshot_date(ctx: Context) -> str:
    return esc(ctx.model["snapshot_at"][:10])


def page(ctx: Context) -> str:
    t = ctx.t
    links = "".join(f'<a href="{ctx.href(name)}">{t(f"nav.{name}")}</a>' for name in LINKS if name in ctx.built)
    finder = pages_assets.search_box(ctx) if ctx.assets is not None else ""
    return f"""
<section class="opening" aria-labelledby="nf-title">
  <h1 id="nf-title">{t("notfound.title")}</h1>
  <p class="lede">{t("notfound.lede", date=snapshot_date(ctx))}</p>
</section>
<section aria-label="{t("search.title")}">
  {finder}
  <p class="links">{links}</p>
</section>
"""
