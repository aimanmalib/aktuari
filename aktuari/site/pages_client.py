"""The year strip every asset page leads with, and the one client-rendered asset page (ADR 0030).

Static asset pages exist only for the statuses in `assets.page_statuses` (ADR 0015: a page per untracked asset made
the build 1.1 GB). Every other asset opens `/aset/?id=<id>`: one page whose script reads the asset's row from the id
index (`search.id_dir`) and fills in parts this module renders once, in each language, as <template> elements: the
year strip for every census year, the lede and status badge for every status, the group-share row for every group.
Numbers and words are therefore formatted here, the same way as on the static pages; the script only picks.
"""

from __future__ import annotations

import json

from aktuari import config
from aktuari.cohorts import DIMENSIONS
from aktuari.site import likethis, outcomes, pages_lifetable, pages_rankbands, rankchart
from aktuari.site.context import DATA_ANCHOR, Context
from aktuari.site.fmt import esc, integer, percent

CELLS = 100  # one square per percent of the year's assets, as in the home census
MARKS = {"active": ' class="a"', "inactive": ' class="x"', "untracked": ""}
CLIENT_SCRIPT = "asset-client.js"


def _census_year(ctx: Context, year: str) -> dict | None:
    return next((y for y in ctx.model["census"]["years"] if str(y["year"]) == year), None)


def _cells(by_status: dict[str, int]) -> str:
    from aktuari.site.pages_home import census_cells  # pages_home imports the asset pages' search box

    order = tuple(s for s in MARKS if s in by_status)
    total = sum(by_status[s] for s in order)
    if not total:
        return ""
    return "".join(f"<i{MARKS[s]}></i>" for s in census_cells(by_status, order))


def year_line(ctx: Context, birth: str | None) -> str:
    """«{active} of the {n} assets CoinMarketCap added in {year} are active today ({share}).», or '' with no year."""
    entry = _census_year(ctx, birth[:4]) if birth else None
    if entry is None:
        return ""
    num = ctx.num
    values = {"active": num(integer(entry["active"])), "n": num(integer(entry["n"])), "year": esc(entry["year"])}
    if entry["share"] is not None:
        return ctx.t("asset.year_line", share=ctx.num(percent(entry["share"])), **values)
    return ctx.t("asset.year_line_few", **values)


def year_section(ctx: Context, birth: str | None) -> str:
    """The asset's year added, as the census counts it: how many assets CoinMarketCap added that year are active,
    inactive and untracked today (PRD K6). Inactive comes second, with the note on what the label means."""
    t = ctx.t
    entry = _census_year(ctx, birth[:4]) if birth else None
    if entry is None:
        return f"""<section class="year" aria-labelledby="a-year">
  <h2 id="a-year">{t("asset.year_title_none")}</h2>
  <p>{t("asset.year_none")}</p>
</section>"""
    year = str(entry["year"])
    counts = entry["by_status"]
    line = year_line(ctx, birth)
    keys = "".join(
        f'<span class="key"><i{MARKS[s]}></i>{t("home.census_" + s)} {ctx.num(integer(counts.get(s, 0)))}</span>'
        for s in MARKS
        if s in counts
    )
    era = config.get(ctx.cfg, "census.era_year")
    note = t("asset.year_inactive_note", n=ctx.num(integer(counts.get("inactive", 0))), era=era)
    source = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("home.table_link")}</a>'
    return f"""<section class="year" aria-labelledby="a-year">
  <h2 id="a-year">{t("asset.year_title", year=esc(year))}</h2>
  <p class="year-line">{line}</p>
  <div class="year-field" aria-hidden="true">{_cells(counts)}</div>
  <p class="year-keys">{keys}</p>
  <p class="caption">{note} {t("asset.year_source", link=source)}</p>
</section>"""


def _templates(ctx: Context) -> str:
    from aktuari.site import pages_assets

    t = ctx.t
    parts = [
        f'<template data-year="{esc(y["year"])}">{year_section(ctx, f"{y['year']}-01-01")}</template>'
        for y in ctx.model["census"]["years"]
    ]
    parts.append(f'<template data-year="">{year_section(ctx, None)}</template>')
    for status in (*pages_assets.STATUSES, "unknown"):
        parts.append(f'<template data-lede="{status}">{t(f"asset.lede_{status}")}</template>')
        parts.append(f'<template data-status="{status}">{pages_assets.status_badge(ctx, status)}</template>')
    for dimension in DIMENSIONS:
        for entry in ctx.model["share"]["groups"][dimension]:
            row = pages_assets.odds_row(ctx, dimension, entry["key"])
            parts.append(f'<template data-odds="{dimension}:{esc(entry["key"])}">{row}</template>')
    return "\n".join(parts)


def _setup(ctx: Context) -> str:
    from aktuari.site import pages_assets

    t = ctx.t
    data = {
        "index": f"/{config.get(ctx.cfg, 'search.index_dir')}/{config.get(ctx.cfg, 'search.id_dir')}/"
        f"{{bucket}}.json?v={ctx.index_version}",
        "bucket": config.get(ctx.cfg, "search.id_bucket"),
        "asset": pages_assets.asset_href(ctx, "{id}"),
        "paged": sorted(ctx.assets.page_statuses),
        "dimensions": list(DIMENSIONS),
        "site": config.get(ctx.cfg, "site.name"),
        "text": {k: t.raw(f"client.{k}") for k in ("loading", "missing", "failed", "cmc_id", "no_birth", "no_groups")},
        "date": ctx.model["snapshot_at"][:10],
        "life": pages_lifetable.client_data(ctx),
        "rank": rankchart.client_data(ctx),
        "bands": pages_rankbands.client_data(ctx),
        "like": likethis.client_data(ctx),
        "outcomes": outcomes.client_data(ctx),
    }
    return json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


def _script() -> str:
    from aktuari.site.build import STATIC, asset_version  # build imports the pages

    return f'<script src="/static/{CLIENT_SCRIPT}?v={asset_version(STATIC / CLIENT_SCRIPT)}" defer></script>'


def page(ctx: Context) -> str:
    """`/aset/?id=<id>`: any asset in the catalogue; an asset with a static page is sent there."""
    from aktuari.site import pages_assets

    t = ctx.t
    if ctx.assets is None:
        return (
            f'<section class="opening"><h1>{t("client.title")}</h1><p class="lede">{t("search.pending")}</p></section>'
        )
    facts = "".join(
        f'<div><dt>{t(f"asset.fact_{name}")}</dt><dd data-isi="{name}"></dd></div>'
        for name in ("status", "birth", "last")
    )
    return f"""
<section class="opening" aria-labelledby="a-title">
  <p class="eyebrow"><a href="{ctx.href("search")}">{t("search.title")}</a> · <span data-isi="cmc"></span></p>
  <h1 id="a-title"><span class="sym" data-isi="symbol">{t("client.title")}</span>
    <span class="name" data-isi="name"></span></h1>
  <p class="lede" data-isi="lede" role="status">{t("client.loading")}</p>
  <noscript><p>{t("client.noscript", link=f'<a href="{ctx.href("search")}">{t("search.title")}</a>')}</p></noscript>
  <div data-isi="miss" hidden>{pages_assets.search_box(ctx)}</div>
</section>
<div class="client" data-isi="body" hidden>
{likethis.client_shell(ctx)}
{pages_lifetable.asset_section(ctx, "")}
{rankchart.section(ctx, "")}
<div data-isi="year"></div>
<section aria-labelledby="a-facts">
  <h2 id="a-facts">{t("asset.facts_title")}</h2>
  <dl class="defs facts">{facts}</dl>
</section>
<section aria-labelledby="a-odds">
  <h2 id="a-odds">{t("asset.odds_title")}</h2>
  {pages_assets.odds_table(ctx, "")}
</section>
{pages_assets.proof_section(ctx, "")}
</div>
<script type="application/json" class="client-data">{_setup(ctx)}</script>
{_templates(ctx)}
{_script()}
"""
