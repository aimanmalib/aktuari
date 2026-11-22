"""Search and asset pages (PRD K10): find an asset by symbol or name, then see how its groups fared and what became
of the assets most like it. The search index itself is written by aktuari.site.search_index."""

from __future__ import annotations

import html
import json

from aktuari import config
from aktuari.cohorts import DIMENSIONS
from aktuari.site.context import DATA_ANCHOR, Context
from aktuari.site.fmt import esc, integer, percent, percent_range

STATUSES = ("active", "inactive", "untracked")


def _status(ctx: Context, status: str | None) -> str:
    key = status if status in STATUSES else "unknown"
    dot = '<span class="dot" aria-hidden="true"></span>'
    return f'<span class="status status-{key}">{dot}{ctx.t(f"asset.status_{key}")}</span>'


def _asset(ctx: Context) -> dict:
    return ctx.assets.by_id[int(ctx.slug)]


def asset_href(ctx: Context, asset_id: int | str) -> str:
    return ctx.href("asset", slug=str(asset_id))


def search_box(ctx: Context, autofocus: bool = False) -> str:
    """The search form. Without JavaScript it sends the query to the search page, which then says it needs JS."""
    t = ctx.t
    focus = " autofocus" if autofocus else ""
    return f"""<form class="finder" role="search" action="{ctx.href("search")}" method="get">
  <label for="q-{ctx.page}">{t("search.label")}</label>
  <div class="finder-row">
    <input id="q-{ctx.page}" name="q" type="search" autocomplete="off" autocapitalize="characters" spellcheck="false"
      enterkeyhint="search" placeholder="{t("search.placeholder")}"{focus}>
    <button type="submit">{t("search.submit")}</button>
  </div>
</form>"""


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
        "max": config.get(ctx.cfg, "search.max_results"),
        "chains": {k: _plain(v) for k, v in chains.items()},
        "status": {s: t.raw(f"asset.status_{s}") for s in STATUSES},
        "text": {k: t.raw(f"search.{k}") for k in ("none", "found", "more", "loading", "failed", "born", "no_birth")},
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
    items = [(t("asset.fact_status"), _status(ctx, row["status"]))]
    if row["birth"]:
        source = f' <span class="muted">({esc(row["birth_source"] or "")})</span>' if row["birth_source"] else ""
        items.append((t("asset.fact_birth"), ctx.num(row["birth"]) + source))
    else:
        items.append((t("asset.fact_birth"), f'<span class="muted">{t("asset.no_birth")}</span>'))
    if row["last"]:
        items.append((t("asset.fact_last"), ctx.num(row["last"])))
    for dimension in DIMENSIONS:
        key = row[dimension]
        entry = ctx.group(dimension, key) if key else None
        value = f'<span class="muted">{t("asset.no_group")}</span>'
        if entry:
            label = ctx.group_label(dimension, entry)
            value = f'<a href="{ctx.href("cohort", slug=f"{dimension}-{key}")}">{label}</a>'
        items.append((t(f"cohorts.dim_{dimension}"), value))
    return "".join(f"<div><dt>{term}</dt><dd>{value}</dd></div>" for term, value in items)


def _odds_row(ctx: Context, dimension: str, key: str | None, horizons: list[int]) -> str:
    entry = ctx.group(dimension, key) if key else None
    if entry is None:
        return ""
    label = ctx.group_label(dimension, entry)
    link = f'<a href="{ctx.href("cohort", slug=f"{dimension}-{key}")}">{label}</a>'
    cells = []

    def label(months: int) -> str:
        return f' data-label="{ctx.t("asset.col_at", months=months)}"'

    for months in horizons:
        row = next((r for r in entry["curve"]["table"] if r["months"] == months), None) if entry["curve"] else None
        if row is None:
            cells.append(f'<td{label(months)}><span class="muted">{ctx.t("cohorts.not_drawn")}</span></td>')
        elif row["at_risk"] == 0:
            # No asset in the group has been observed this long: the step curve would only repeat its last value.
            cells.append(f'<td{label(months)}><span class="muted">{ctx.t("asset.not_reached")}</span></td>')
        else:
            share = ctx.num(percent(row["survival"]))
            cells.append(
                f"<td{label(months)}>{share} <small>{ctx.num(percent_range(row['lower'], row['upper']))}</small></td>"
            )
    return (
        f'<tr><th scope="row"><span class="dim">{ctx.t(f"cohorts.dim_{dimension}")}</span> {link}</th>'
        f'<td data-label="{ctx.t("cohorts.col_n")}">{ctx.num(integer(entry["n"]))}</td>{"".join(cells)}</tr>'
    )


def _odds(ctx: Context, row: dict) -> str:
    t = ctx.t
    horizons = config.get(ctx.cfg, "assets.horizons_months")
    rows = "".join(_odds_row(ctx, d, row[d], horizons) for d in DIMENSIONS)
    if not rows:
        return f"<p>{t('asset.odds_none')}</p>"
    heads = "".join(f'<th scope="col">{t("asset.col_at", months=m)}</th>' for m in horizons)
    source = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("home.table_link")}</a>'
    return f"""<div class="scroll" tabindex="0" role="region" aria-labelledby="a-odds">
  <table class="groups odds">
  <thead><tr><th scope="col">{t("cohorts.col_group")}</th><th scope="col">{t("cohorts.col_n")}</th>{heads}</tr></thead>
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
            f'<li><a href="{asset_href(ctx, peer["id"])}"><span class="sym">{esc(peer["symbol"])}</span> '
            f'<span class="name">{esc(peer["name"])}</span></a>'
            f'<span class="meta">{t("asset.born_short", date=esc(peer["birth"]))}{last}</span>'
            f"{_status(ctx, peer['status'])}</li>"
        )
    return f'<ol class="peers">{"".join(items)}</ol>'


def asset(ctx: Context) -> str:
    t, row = ctx.t, _asset(ctx)
    lede_key = f"asset.lede_{row['status']}" if row["status"] in STATUSES else "asset.lede_unknown"
    return f"""
<section class="opening" aria-labelledby="a-title">
  <p class="eyebrow"><a href="{ctx.href("search")}">{t("search.title")}</a> · {t("asset.cmc_id", id=esc(row["id"]))}</p>
  <h1 id="a-title"><span class="sym">{esc(row["symbol"])}</span> <span class="name">{esc(row["name"])}</span></h1>
  <p class="lede">{t(lede_key)}</p>
</section>
<section aria-labelledby="a-facts">
  <h2 id="a-facts">{t("asset.facts_title")}</h2>
  <dl class="defs facts">{_facts(ctx, row)}</dl>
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
<section class="proof" aria-labelledby="a-proof" data-proof="/api/bukti/{esc(row["id"])}">
  <h2 id="a-proof">{t("asset.proof_title")}</h2>
  <p>{t("asset.proof_text", minutes=config.get(ctx.cfg, "proof.cache_seconds") // 60)}</p>
  <button type="button" class="proof-run">{t("asset.proof_button")}</button>
  <p class="proof-status" role="status" aria-live="polite" data-loading="{t("asset.proof_loading")}"
    data-failed="{t("asset.proof_failed")}"></p>
  <pre class="proof-out" hidden></pre>
</section>
"""
