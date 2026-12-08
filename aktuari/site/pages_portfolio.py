"""`/semak/`: check a list of up to `portfolio.max_items` symbols or CoinMarketCap ids at once (ADR 0048).

For each entry the page shows the asset it matched, its status on CoinMarketCap, its rank in the latest monthly
ranking and the share of assets of its rank band and age that left the ranking within a year: the number its
"Coins like this one" card prints (ADR 0041), read from the search index (ADR 0040), so there is no second
computation and no API call. The script (`portfolio.js`) does the matching in the reader's browser; this module only
renders the form, the empty table and the words. A base rate from past rankings, not advice on any asset.
"""

from __future__ import annotations

import json

from aktuari import config
from aktuari.site.context import Context
from aktuari.site.fmt import esc, integer

ANCHOR = "portfolio"
SCRIPT = "portfolio.js"
# Words the script fills in; each is a locale key under "portfolio.".
SCRIPT_TEXT = (
    "loading",
    "failed",
    "empty",
    "summary",
    "range",
    "cut",
    "missing",
    "shared",
    "id_note",
    "no_rate_gone",
    "no_rate_other",
    "rank",
    "unranked",
)


def _script() -> str:
    from aktuari.site.build import STATIC, asset_version  # build imports the pages

    return f'<script src="/static/{SCRIPT}?v={asset_version(STATIC / SCRIPT)}" defer></script>'


def setup(ctx: Context) -> dict:
    """What portfolio.js needs: where the index files are, the links, the limits and the words."""
    from aktuari.site.pages_assets import STATUSES, asset_href

    t = ctx.t
    return {
        "index": f"/{config.get(ctx.cfg, 'search.index_dir')}/{{key}}.json?v={ctx.index_version}",
        "ids": f"/{config.get(ctx.cfg, 'search.index_dir')}/{config.get(ctx.cfg, 'search.id_dir')}/"
        f"{{bucket}}.json?v={ctx.index_version}",
        "bucket": config.get(ctx.cfg, "search.id_bucket"),
        "max": config.get(ctx.cfg, "portfolio.max_items"),
        "asset": asset_href(ctx, "{id}"),
        "client": ctx.href("asset_client") + "?id={id}",
        "search": ctx.href("search") + "?q={q}",
        "paged": sorted(ctx.assets.page_statuses),
        "status": {s: t.raw(f"asset.status_{s}") for s in STATUSES},
        "text": {k: t.raw(f"portfolio.{k}") for k in SCRIPT_TEXT},
    }


def page(ctx: Context) -> str:
    t = ctx.t
    limit = integer(config.get(ctx.cfg, "portfolio.max_items"))
    opening = f"""
<section class="opening" aria-labelledby="p-title">
  <h1 id="p-title">{t("portfolio.title")}</h1>
  <p class="lede">{t("portfolio.lede", max=limit, window=integer(config.get(ctx.cfg, "rank_hazard.window_months")))}</p>
</section>"""
    if ctx.assets is None or ctx.life is None:
        return opening + f"<p>{t('search.pending')}</p>"
    example = " ".join(config.get(ctx.cfg, "portfolio.example"))
    window = integer(config.get(ctx.cfg, "rank_hazard.window_months"))
    data = json.dumps(setup(ctx), ensure_ascii=False).replace("</", "<\\/")
    method = f'<a href="{ctx.href("lifetable", anchor="calibration")}">{t("portfolio.method_link")}</a>'
    heads = "".join(
        f'<th scope="col" class="pf-{key}">{t(f"portfolio.col_{key}", window=window)}</th>'
        for key in ("asset", "status", "rank", "rate")
    )
    return f"""{opening}
<section class="pf" id="{ANCHOR}" aria-labelledby="p-title">
  <form class="pf-form" action="{ctx.href("portfolio")}" method="get">
    <label for="pf-q">{t("portfolio.label", max=limit)}</label>
    <textarea id="pf-q" name="q" rows="3" autocomplete="off" autocapitalize="characters" spellcheck="false"
      placeholder="{esc(example)}"></textarea>
    <p class="pf-actions"><button class="button" type="submit">{t("portfolio.submit")}</button>
    <a class="pf-example" href="{ctx.href("portfolio")}?q={esc(example.replace(" ", "+"))}">
    {t("portfolio.example")}</a></p>
  </form>
  <script type="application/json" class="portfolio-data">{data}</script>
  <noscript><p>{t("portfolio.noscript")}</p></noscript>
  <p class="search-status pf-said" role="status" aria-live="polite"></p>
  <div class="scroll pf-scroll" tabindex="0" role="region" aria-label="{t("portfolio.title")}" hidden>
  <table class="pf-table"><thead><tr>{heads}</tr></thead><tbody></tbody></table></div>
  <p class="caption pf-note">{t("portfolio.note", window=window, link=method)}</p>
</section>
{_script()}
"""
