"""The symbols page (ADR 0029): how many listed assets share a symbol, the most shared symbols and a few well-known
ones. Counts come from the model's `symbols` section; each symbol row links to the search for it."""

from __future__ import annotations

from urllib.parse import quote

from aktuari.site.context import DATA_ANCHOR, Context
from aktuari.site.fmt import esc, integer


def headline(ctx: Context, linked: bool = True) -> str:
    section = ctx.model["symbols"]
    num = ctx.num if linked else esc
    return ctx.t(
        "symbols.headline", sharing=num(integer(section["assets_sharing"])), total=num(integer(section["assets"]))
    )


def search_href(ctx: Context, symbol: str) -> str:
    return f"{ctx.href('search')}?q={quote(symbol)}"


def _table(ctx: Context, rows: list[dict], heading_id: str, title_key: str) -> str:
    t = ctx.t
    body = "".join(
        f'<tr><th scope="row"><span class="sym">{esc(row["symbol"])}</span></th>'
        f"<td>{ctx.num(integer(row['n']))}</td><td>{ctx.num(integer(row['active']))}</td>"
        f'<td><a href="{search_href(ctx, row["symbol"])}">{t("symbols.search_link")}</a></td></tr>'
        for row in rows
    )
    return f"""
<section aria-labelledby="{heading_id}">
  <h2 id="{heading_id}">{t(title_key)}</h2>
  <div class="scroll" tabindex="0" role="region" aria-labelledby="{heading_id}"><table class="groups">
    <thead><tr><th scope="col">{t("symbols.col_symbol")}</th><th scope="col">{t("symbols.col_n")}</th>
    <th scope="col">{t("symbols.col_active")}</th><th scope="col">{t("symbols.col_search")}</th></tr></thead>
    <tbody>{body}</tbody>
  </table></div>
</section>"""


def symbols(ctx: Context) -> str:
    t, section = ctx.t, ctx.model["symbols"]
    lede = t(
        "symbols.lede",
        shared=ctx.num(integer(section["shared_symbols"])),
        unique=ctx.num(integer(section["unique"])),
        active_sharing=ctx.num(integer(section["active_sharing_active"])),
        active=ctx.num(integer(section["active"])),
        active_symbols=ctx.num(integer(section["active_shared_symbols"])),
    )
    source = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("symbols.source_link")}</a>'
    caption = t("symbols.caption", date=ctx.num(ctx.model["snapshot_at"][:10]), link=source)
    return f"""
<section class="opening" aria-labelledby="s-title">
  <h1 id="s-title">{headline(ctx)}</h1>
  <p class="lede">{lede}</p>
</section>
{_table(ctx, section["top"], "s-top", "symbols.top_title")}
{_table(ctx, section["spotlight"], "s-spot", "symbols.spot_title")}
<p class="caption">{caption}</p>
"""
