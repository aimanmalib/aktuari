"""Page bodies. Each function returns the HTML inside <main>; the layout is applied by aktuari.site.build."""

from __future__ import annotations

from aktuari import config
from aktuari.catalogue import Assets
from aktuari.site import (
    pages_assets,
    pages_client,
    pages_cohorts,
    pages_fate,
    pages_groups,
    pages_home,
    pages_lifetable,
    pages_notfound,
    pages_portfolio,
    pages_receipts,
    pages_symbols,
)
from aktuari.site.context import DATA_ANCHOR, PATHS, Context
from aktuari.site.fmt import esc, integer

__all__ = ["DATA_ANCHOR", "PATHS", "Assets", "Context", "PAGES", "instances", "title"]


def _new_terms(ctx: Context, code) -> list[tuple[str, dict]]:
    """The definitions ADR 0029 added: findings within a year, the derivatives group and shared symbols."""
    cfg, model = ctx.cfg, ctx.model
    chains = config.get(cfg, "groups.chains")
    derivatives = sum(
        row["n"]
        for entry in model["year_findings"]["groups"].get("chain", [])
        for row in entry["groups"]
        if row["key"] == chains["derivatives_key"]
    )
    year = model["year_findings"]["excluded_year"]
    rule = config.get(cfg, "findings")
    symbols_link = f'<a href="{ctx.href("symbols")}">{ctx.t("symbols.title")}</a>'
    return [
        (
            "year",
            {
                "n": integer(rule["min_n_per_group"]),
                "level": f"{config.get(cfg, 'census.confidence_level') * 100:g}%",
                "d": rule["min_diff_points"],
                "year": str(year) if year is not None else "-",
            },
        ),
        (
            "derivatives",
            {
                "n": ctx.num(integer(derivatives)),
                "suffix": " ".join(code(x) for x in chains["derivatives_name_suffixes"]),
                "native": ctx.t("cohorts.label_native"),
            },
        ),
        ("symbols", {"shared": ctx.num(integer(model["symbols"]["shared_symbols"])), "link": symbols_link}),
    ]


def glossary(ctx: Context) -> str:
    """The words the site uses, in plain language (config site.glossary lists them, locales hold the text)."""
    t = ctx.t
    items = "".join(
        f"<div><dt>{t(f'glossary.{k}_term')}</dt><dd>{t(f'glossary.{k}_text')}</dd></div>"
        for k in config.get(ctx.cfg, "site.glossary")
    )
    return f"""
<section id="m-words" aria-labelledby="m-words-title">
  <h2 id="m-words-title">{t("glossary.title")}</h2>
  <dl class="defs">{items}</dl>
</section>"""


def method(ctx: Context) -> str:
    t, cfg, counts, share = ctx.t, ctx.cfg, ctx.model["counts"], ctx.model["share"]
    code = lambda text: f"<code>{esc(text)}</code>"  # noqa: E731
    level = f"{share['confidence'] * 100:g}%"
    terms = [
        ("birth", {"field": code(share["birth_field"])}),
        ("event", {"status": code(config.get(cfg, "share.inactive_status"))}),
        ("no_end", {}),
        ("excluded", {"statuses": ", ".join(code(s) for s in share["excluded"])}),
        ("cohort", {}),
        ("min_n", {"n": integer(share["min_n"])}),
        ("ci", {"level": level}),
        ("census", {"field": code(ctx.model["census"]["year_field"])}),
        ("era", pages_cohorts.era(ctx)),
        *_new_terms(ctx, code),
        *pages_lifetable.method_terms(ctx),
    ]
    defs = "".join(
        f"<div><dt>{t(f'method.{k}_term')}</dt><dd>{t(f'method.{k}_text', **v)}</dd></div>" for k, v in terms
    )
    rows = [(t("method.count_assets"), counts["assets"])]
    rows += [(t("method.count_status", status=code(s)), n) for s, n in counts["by_status"].items()]
    rows += [
        (t("method.count_excluded"), sum(share["excluded"].values())),
        (t("method.count_no_birth"), sum(share["no_birth"].values())),
        (t("method.count_used"), share["overall"]["n"]),
        (t("method.count_events"), share["overall"]["inactive"]),
    ]
    count_rows = "".join(f'<tr><th scope="row">{label}</th><td>{ctx.num(integer(n))}</td></tr>' for label, n in rows)
    return f"""
<section class="opening" aria-labelledby="m-title">
  <h1 id="m-title">{t("method.title")}</h1>
  <p class="lede">{t("method.lede")}</p>
</section>
{glossary(ctx)}
<section aria-labelledby="m-defs">
  <h2 id="m-defs">{t("method.defs_title")}</h2>
  <dl class="defs">{defs}</dl>
</section>
<section class="prose">{ctx.content("method")}</section>
<section class="prose" id="m-life">{ctx.content("method-life" if ctx.life is not None else "method-life-off")}</section>
<section aria-labelledby="m-counts">
  <h2 id="m-counts">{t("method.counts_title")}</h2>
  <table class="ledger">
    <tbody>{count_rows}
    <tr><th scope="row">{t("method.snapshot")}</th><td>{esc(ctx.model["snapshot_at"])}</td></tr></tbody>
  </table>
</section>
"""


PAGES = {
    "home": pages_home.home,
    "search": pages_assets.search,
    "asset": pages_assets.asset,
    "asset_client": pages_client.page,
    "cohorts": pages_cohorts.cohorts,
    "cohort": pages_cohorts.cohort,
    "fate": pages_fate.fate,
    "findings": pages_groups.findings,
    "finding": pages_groups.finding,
    "method": method,
    "symbols": pages_symbols.symbols,
    "lifetable": pages_lifetable.page,
    "portfolio": pages_portfolio.page,
    "receipts": pages_receipts.receipts,
    "feedback": pages_fate.feedback,
    "notfound": pages_notfound.page,
}
TITLES = {
    "cohort": pages_cohorts.cohort_title,
    "finding": pages_groups.finding_title,
    "asset": pages_assets.asset_title,
    "asset_client": lambda ctx: ctx.t("client.title"),
    "home": lambda ctx: pages_home.headline(ctx, linked=False),
    "symbols": lambda ctx: pages_symbols.headline(ctx, linked=False),
    "lifetable": lambda ctx: pages_lifetable.headline(ctx, linked=False),
}


def instances(document: dict, assets: Assets | None = None, life: object | None = None) -> list[tuple[str, str]]:
    """Every (page, slug) the model calls for: one page per share group and per finding, one per catalogue asset whose
    status gets a page and the client-rendered asset page (when there is a catalogue), one of each other page."""
    out = []
    for page, path in PATHS.items():
        if page == "asset":
            out += [(page, str(row["id"])) for row in (assets.paged() if assets else [])]
        elif page == "asset_client":
            out += [(page, "")] if assets else []
        elif page == "cohort":
            out += [(page, slug) for slug in pages_cohorts.instances(document)]
        elif page == "lifetable":
            out += [(page, "")] if life is not None else []
        elif page == "portfolio":  # reads the search index's rank fields (ADR 0048)
            out += [(page, "")] if life is not None and assets else []
        elif page == "finding":
            out += [(page, f["id"]) for f in document["findings"]]
        elif "{slug}" not in path:
            out.append((page, ""))
    return out


def title(ctx: Context) -> str:
    return TITLES[ctx.page](ctx) if ctx.page in TITLES else ctx.t(f"{ctx.page}.title")
