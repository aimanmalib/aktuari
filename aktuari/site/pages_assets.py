"""Search and asset pages (PRD K10): find an asset by symbol or name, then see how its groups fared and what became
of the assets most like it. The search index itself is written by aktuari.site.search_index."""

from __future__ import annotations

import html
import json
from urllib.parse import quote

from aktuari import config, recorded
from aktuari import proof as proofmod
from aktuari.cohorts import DIMENSIONS
from aktuari.site import likethis, pages_client, pages_lifetable, rankchart
from aktuari.site.context import DATA_ANCHOR, Context
from aktuari.site.fmt import esc, integer, percent, percent_range

STATUSES = ("active", "inactive", "untracked")
SEARCH_TEXT = ("none", "found", "more", "loading", "failed", "born", "no_birth", "rank", "id", "rate")


def status_badge(ctx: Context, status: str | None) -> str:
    key = status if status in STATUSES else "unknown"
    dot = '<span class="dot" aria-hidden="true"></span>'
    return f'<span class="status status-{key}">{dot}{ctx.t(f"asset.status_{key}")}</span>'


def _asset(ctx: Context) -> dict:
    return ctx.assets.by_id[int(ctx.slug)]


def asset_href(ctx: Context, asset_id: int | str) -> str:
    return ctx.href("asset", slug=str(asset_id))


def any_asset_href(ctx: Context, row: dict) -> str:
    """The static page of an asset that has one, else the client-rendered page for its id (ADR 0030)."""
    if ctx.assets.has_page(row):
        return asset_href(ctx, row["id"])
    return f"{ctx.href('asset_client')}?id={row['id']}"


def search_box(ctx: Context, autofocus: bool = False, label: str = "") -> str:
    """The search form. Without JavaScript it sends the query to the search page, which then says it needs JS.
    `label` replaces the short field label (the home page asks its question there)."""
    t = ctx.t
    focus = " autofocus" if autofocus else ""
    return f"""<form class="finder" role="search" action="{ctx.href("search")}" method="get">
  <label for="q-{ctx.page}">{label or t("search.label")}</label>
  <div class="finder-row">
    <input id="q-{ctx.page}" name="q" type="search" autocomplete="off" autocapitalize="characters" spellcheck="false"
      enterkeyhint="search" placeholder="{t("search.placeholder")}"{focus}>
    <button type="submit">{t("search.submit")}</button>
  </div>
</form>"""


def examples(ctx: Context) -> str:
    """One-click examples under the home page search (`home.examples`): catalogue ids link to their asset page with the
    catalogue name, symbols link to the search with how many listed assets share them. Ids not in the catalogue are
    skipped; nothing to show = no list."""
    links = []
    for entry in ctx.cfg.get("home", {}).get("examples", []):
        if "symbol" in entry:
            symbol = entry["symbol"].strip().upper()
            n = ctx.assets.symbol_count(symbol)
            if n:
                label = ctx.t("home.example_symbol", symbol=esc(symbol), n=integer(n))
                links.append(f'<a href="{ctx.href("search")}?q={quote(symbol)}">{label}</a>')
        elif (row := ctx.assets.by_id.get(entry["id"])) is not None:
            links.append(f'<a href="{any_asset_href(ctx, row)}">{esc(row["name"])}</a>')
    if not links:
        return ""
    items = "".join(f"<li>{link}</li>" for link in links)
    label = ctx.t("home.examples_label")
    return (
        f'<nav class="examples" id="examples" aria-label="{label}">'
        f'<span aria-hidden="true">{label}</span><ul>{items}</ul></nav>'
    )


def search(ctx: Context) -> str:
    t = ctx.t
    if ctx.assets is None:
        return f"""
<section class="opening" aria-labelledby="s-title">
  <h1 id="s-title">{t("search.title")}</h1>
  <p class="lede">{t("search.pending")}</p>
</section>"""
    chains = {e["key"]: ctx.group_label("chain", e) for e in ctx.model["groups"]["chain"]["groups"]}
    setup = {
        "index": f"/{config.get(ctx.cfg, 'search.index_dir')}/{{key}}.json?v={ctx.index_version}",
        "asset": asset_href(ctx, "{id}"),
        "client": ctx.href("asset_client") + "?id={id}",
        "max": config.get(ctx.cfg, "search.max_results"),
        "window": config.get(ctx.cfg, "rank_hazard.window_months"),
        "paged": sorted(ctx.assets.page_statuses),
        "chains": {k: _plain(v) for k, v in chains.items()},
        "status": {s: t.raw(f"asset.status_{s}") for s in STATUSES},
        "text": {k: t.raw(f"search.{k}") for k in SEARCH_TEXT},
    }
    data = json.dumps(setup, ensure_ascii=False).replace("</", "<\\/")
    return f"""
<section class="opening" aria-labelledby="s-title">
  <h1 id="s-title">{t("search.title")}</h1>
  <p class="lede">{t("search.lede", n=ctx.num(integer(len(ctx.assets.rows))))}</p>
</section>
<section class="search" aria-labelledby="s-title">
  {search_box(ctx, autofocus=True)}
  <script type="application/json" class="search-data">{data}</script>
  <noscript><p>{t("search.noscript")}</p></noscript>
  <p class="search-status" role="status" aria-live="polite"></p>
  <ol class="results"></ol>
</section>
"""


def _plain(html_text: str) -> str:
    """Locale labels are HTML-escaped for pages; the search script sets text, so it gets them unescaped."""
    return html.unescape(html_text)


def asset_title(ctx: Context) -> str:
    row = _asset(ctx)
    return esc(f"{row['symbol']} · {row['name']}" if row["name"] else row["symbol"])


def _facts(ctx: Context, row: dict) -> str:
    t = ctx.t
    items = [(t("asset.fact_status"), status_badge(ctx, row["status"]))]
    if row["birth"]:
        source = f' <span class="muted">({esc(row["birth_source"] or "")})</span>' if row["birth_source"] else ""
        items.append((t("asset.fact_birth"), ctx.num(row["birth"]) + source))
    else:
        items.append((t("asset.fact_birth"), f'<span class="muted">{t("asset.no_birth")}</span>'))
    if row["last"]:
        items.append((t("asset.fact_last"), ctx.num(row["last"])))
    for dimension in DIMENSIONS:
        key = row[dimension]
        entry = ctx.share_group(dimension, key) if key else None
        value = f'<span class="muted">{t("asset.no_group")}</span>'
        if entry:
            label = ctx.group_label(dimension, entry)
            value = f'<a href="{ctx.href("cohort", slug=f"{dimension}-{key}")}">{label}</a>'
        items.append((t(f"cohorts.dim_{dimension}"), value))
    return "".join(f"<div><dt>{term}</dt><dd>{value}</dd></div>" for term, value in items)


def odds_row(ctx: Context, dimension: str, key: str | None) -> str:
    entry = ctx.share_group(dimension, key) if key else None
    if entry is None:
        return ""
    t = ctx.t
    label = ctx.group_label(dimension, entry)
    link = f'<a href="{ctx.href("cohort", slug=f"{dimension}-{key}")}">{label}</a>'
    if dimension == "quarter":
        left_out = ctx.assets.left_out_in_quarter(key)
        if left_out:
            link += f' <span class="left-out">{t("asset.quarter_untracked", n=ctx.num(integer(left_out)))}</span>'
    if entry["share"] is None:
        share = f'<span class="muted">{t("share.too_few")}</span>'
    else:
        interval = ctx.num(percent_range(entry["lower"], entry["upper"]))
        share = f"{ctx.num(percent(entry['share']))} <small>{interval}</small>"
    return (
        f'<tr><th scope="row"><span class="dim">{t(f"cohorts.dim_{dimension}")}</span> {link}</th>'
        f'<td data-label="{t("cohorts.col_n")}">{ctx.num(integer(entry["n"]))}</td>'
        f'<td data-label="{t("cohorts.col_inactive")}">{ctx.num(integer(entry["inactive"]))}</td>'
        f'<td data-label="{t("cohorts.col_share")}">{share}</td></tr>'
    )


def _odds(ctx: Context, row: dict) -> str:
    rows = "".join(odds_row(ctx, d, row[d]) for d in DIMENSIONS)
    return odds_table(ctx, rows) if rows else f"<p>{ctx.t('asset.odds_none')}</p>"


def odds_table(ctx: Context, rows: str) -> str:
    """The group-share table; the client-rendered page fills its body from <template> rows (ADR 0030)."""
    t = ctx.t
    source = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("home.table_link")}</a>'
    return f"""<div class="scroll" tabindex="0" role="region" aria-labelledby="a-odds">
  <table class="groups odds">
  <thead><tr><th scope="col">{t("cohorts.col_group")}</th><th scope="col">{t("cohorts.col_n")}</th>
  <th scope="col">{t("cohorts.col_inactive")}</th><th scope="col">{t("cohorts.col_share")}</th></tr></thead>
  <tbody>{rows}</tbody></table></div>
  <p class="caption">{t("asset.odds_caption", link=source)}</p>"""


def _similar(ctx: Context, row: dict) -> str:
    t = ctx.t
    peers = ctx.assets.similar(row["id"])
    if not peers:
        return f"<p>{t('asset.similar_none')}</p>"
    items = []
    for peer in peers:
        last = f" · {t('asset.last_short', date=esc(peer['last']))}" if peer["last"] else ""
        items.append(
            f'<li><a href="{any_asset_href(ctx, peer)}"><span class="sym">{esc(peer["symbol"])}</span> '
            f'<span class="name">{esc(peer["name"])}</span></a>'
            f'<span class="meta">{t("asset.born_short", date=esc(peer["birth"]))}{last}</span>'
            f"{status_badge(ctx, peer['status'])}</li>"
        )
    return f'<p class="mix">{_mix(ctx, row)}</p><ol class="peers">{"".join(items)}</ol>'


def _mix(ctx: Context, row: dict) -> str:
    """How the whole similarity group stands, every status counted (ADR 0030): «21 assets share its quarter, tag and
    chain: 10 active, 11 untracked»."""
    t = ctx.t
    mix = ctx.assets.similar_mix(row["id"])
    parts = ", ".join(f"{ctx.num(integer(n))} {t('home.census_' + s)}" for s, n in mix.items())
    return t("asset.similar_mix", n=ctx.num(integer(sum(mix.values()))), parts=parts)


# Why a live call was not made, as the proof endpoint names it.
PROOF_REASONS = (*proofmod.REASONS, recorded.RECORDED)


def proof_section(ctx: Context, asset_id: int | str) -> str:
    """The live-call button; site.js states in words whether the reply is live or cached, and why."""
    t = ctx.t
    minutes = config.get(ctx.cfg, "proof.cache_seconds") // 60
    raw = t.raw  # plain text in a JSON script block; site.js fills {status}, {age}, …
    words = {name: raw(f"asset.proof_{name}") for name in ("loading", "failed", "live", "cached")}
    words["minutes"], words["hours"] = raw("asset.proof_age_minutes"), raw("asset.proof_age_hours")
    words["reasons"] = {
        name: raw(f"asset.proof_reason_{name}").replace("{minutes}", str(minutes)) for name in PROOF_REASONS
    }
    data = json.dumps(words, ensure_ascii=False).replace("</", "<\\/")
    return f"""<section class="proof" aria-labelledby="a-proof" data-proof="/api/bukti/{esc(asset_id)}">
  <h2 id="a-proof">{t("asset.proof_title")}</h2>
  <p>{t("asset.proof_text", minutes=minutes)}</p>
  <button type="button" class="proof-run">{t("asset.proof_button")}</button>
  <p class="proof-status" role="status" aria-live="polite"></p>
  <pre class="proof-out" hidden></pre>
  <script type="application/json" class="proof-words">{data}</script>
</section>"""


def _symbol_line(ctx: Context, row: dict) -> str:
    """How many other listed assets use this asset's symbol (ADR 0029), linked to the search for it."""
    others, active = ctx.assets.symbol_peers(row["id"])
    symbol = f'<span class="sym">{esc(row["symbol"])}</span>'
    if not others:
        return ctx.t("asset.symbol_none", symbol=symbol)
    link = f'<a href="{ctx.href("symbols")}">{ctx.t("asset.symbol_link")}</a>'
    if row["symbol"].strip():
        link = f'<a href="{ctx.href("search")}?q={quote(row["symbol"].strip())}">{ctx.t("asset.symbol_link")}</a>'
    return ctx.t(
        "asset.symbol_line", n=ctx.num(integer(others)), active=ctx.num(integer(active)), symbol=symbol, link=link
    )


def asset(ctx: Context) -> str:
    t, row = ctx.t, _asset(ctx)
    lede_key = f"asset.lede_{row['status']}" if row["status"] in STATUSES else "asset.lede_unknown"
    return f"""
<section class="opening" aria-labelledby="a-title">
  <p class="eyebrow"><a href="{ctx.href("search")}">{t("search.title")}</a> · {t("asset.cmc_id", id=esc(row["id"]))}</p>
  <h1 id="a-title"><span class="sym">{esc(row["symbol"])}</span> <span class="name">{esc(row["name"])}</span></h1>
  <p class="lede">{t(lede_key)}</p>
</section>
{likethis.card(ctx, row["id"], year_line=pages_client.year_line(ctx, row["birth"]))}
{pages_lifetable.asset_section(ctx, row["id"])}
{rankchart.section(ctx, row["id"])}
{pages_client.year_section(ctx, row["birth"])}
<section aria-labelledby="a-facts">
  <h2 id="a-facts">{t("asset.facts_title")}</h2>
  <dl class="defs facts">{_facts(ctx, row)}</dl>
  <p class="symbol-line">{_symbol_line(ctx, row)}</p>
</section>
<section aria-labelledby="a-odds">
  <h2 id="a-odds">{t("asset.odds_title")}</h2>
  {_odds(ctx, row)}
</section>
<section aria-labelledby="a-similar">
  <h2 id="a-similar">{t("asset.similar_title", n=config.get(ctx.cfg, "assets.similar_count"))}</h2>
  <p>{t("asset.similar_text")}</p>
  {_similar(ctx, row)}
</section>
{proof_section(ctx, row["id"])}
"""
