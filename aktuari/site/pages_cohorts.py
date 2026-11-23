"""Share pages (ADR 0004, 0013): the share of assets inactive on CoinMarketCap by quarter added, primary tag and
chain. The cohort index, one page per group, and the chart and table the home and asset pages reuse."""

from __future__ import annotations

from aktuari import config
from aktuari.cohorts import DIMENSIONS
from aktuari.site import sharechart
from aktuari.site.context import DATA_ANCHOR, DOWNLOADS, Context
from aktuari.site.fmt import integer, percent, percent_range

SHARES_CSV = "shares.csv"


def _split(slug: str) -> tuple[str, str]:
    dimension, _, key = slug.partition("-")
    return dimension, key


def rows(ctx: Context, dimension: str) -> list[dict]:
    """The model's share rows for one dimension, each with its display label (escaped)."""
    return [{**row, "label": ctx.group_label(dimension, row)} for row in ctx.model["share"]["groups"][dimension]]


def share_text(ctx: Context, row: dict) -> str:
    """'18.2% (95% CI 17.4–18.9%)' with each number linked to its source."""
    return ctx.t(
        "share.value", share=ctx.num(percent(row["share"])), ci=ctx.num(percent_range(row["lower"], row["upper"]))
    )


def _words(ctx: Context, dimension: str) -> dict[str, str]:
    t = ctx.t
    return {
        "title": t(f"share.chart_{dimension}"),
        "desc": t(f"share.chart_{dimension}_desc"),
        "mark": t("share.mark", label="{label}", share="{share}", ci="{ci}", n="{n}"),
        "too_few": t("share.mark_few", label="{label}", n="{n}"),
        "few": t("share.few", n="{n}"),
        "overall": t("share.overall_line", share="{share}"),
        "strip": t("share.strip"),
    }


def figure(
    ctx: Context,
    dimension: str,
    chart_id: str,
    highlight: str | tuple[str, ...] | None = None,
    caption: str = "",
    source: str = "",
) -> str:
    """The dimension's chart in a wide and a narrow shape (CSS shows one). `source` (HTML) follows the caption."""
    data = rows(ctx, dimension)
    if not data:
        return ""
    words = _words(ctx, dimension)
    overall = ctx.model["share"]["overall"]["share"]
    svgs = []
    for kind in sharechart.FONT:
        cid = f"{chart_id}-{kind}"
        if dimension == "quarter":
            step = config.get(ctx.cfg, f"site.share_year_step.{kind}")
            svgs.append(sharechart.timeline(data, kind, words, cid, overall, step, highlight))
        else:
            svgs.append(sharechart.ladder(data, kind, words, cid, overall, highlight))
    return f"""
<figure class="plate share-plate">
  <figcaption>{caption or words["title"]}{source}</figcaption>
  <div class="plate-art">{"".join(svgs)}</div>
</figure>"""


def table(ctx: Context, dimension: str, highlight: str | None = None) -> str:
    t = ctx.t
    body = []
    for row in rows(ctx, dimension):
        link = f'<a href="{ctx.href("cohort", slug=f"{dimension}-{row['key']}")}">{row["label"]}</a>'
        here = ' class="is-here"' if row["key"] == highlight else ""
        if row["share"] is None:
            share = f'<span class="muted">{t("share.too_few")}</span>'
        else:
            share = f"{percent(row['share'])} <small>{percent_range(row['lower'], row['upper'])}</small>"
        body.append(
            f'<tr{here}><th scope="row">{link}</th><td>{integer(row["n"])}</td>'
            f'<td class="opt">{integer(row["inactive"])}</td><td>{share}</td></tr>'
        )
    source = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("home.table_link")}</a>'
    return f"""<div class="scroll" tabindex="0" role="region" aria-labelledby="c-{dimension}">
  <table class="groups" aria-describedby="c-{dimension}-note">
  <thead><tr><th scope="col">{t("cohorts.col_group")}</th><th scope="col">{t("cohorts.col_n")}</th>
  <th scope="col" class="opt">{t("cohorts.col_inactive")}</th><th scope="col">{t("cohorts.col_share")}</th></tr></thead>
  <tbody>{"".join(body)}</tbody></table></div>
  <p class="caption" id="c-{dimension}-note">{t("cohorts.table_caption", link=source)}</p>"""


def cohorts(ctx: Context) -> str:
    t = ctx.t
    sections = []
    for dimension in DIMENSIONS:
        sections.append(f"""
<section aria-labelledby="c-{dimension}">
  <h2 id="c-{dimension}">{t(f"cohorts.dim_{dimension}")}</h2>
  <p>{t(f"cohorts.dim_{dimension}_text")}</p>
  {figure(ctx, dimension, f"c-{dimension}-chart")}
  {table(ctx, dimension)}
</section>""")
    download = f'<a href="/{DOWNLOADS}{SHARES_CSV}" download>{SHARES_CSV}</a>'
    min_n = integer(ctx.model["share"]["min_n"])
    return f"""
<section class="opening" aria-labelledby="c-title">
  <h1 id="c-title">{t("cohorts.title")}</h1>
  <p class="lede">{t("cohorts.lede", n=min_n)}</p>
</section>
{"".join(sections)}
<p class="downloads">{t("cohorts.download", link=download)}</p>
"""


def cohort_title(ctx: Context) -> str:
    dimension, key = _split(ctx.slug)
    return ctx.t(
        "cohort.title",
        dimension=ctx.t(f"cohorts.dim_{dimension}"),
        label=ctx.group_label(dimension, ctx.share_group(dimension, key)),
    )


def cohort(ctx: Context) -> str:
    t = ctx.t
    dimension, key = _split(ctx.slug)
    entry = ctx.share_group(dimension, key)
    label = ctx.group_label(dimension, entry)
    lede = [t("cohort.lede", n=ctx.num(integer(entry["n"])), inactive=ctx.num(integer(entry["inactive"])))]
    if entry["share"] is None:
        lede.append(t("cohort.too_few", min=integer(ctx.model["share"]["min_n"])))
    else:
        lede.append(t("cohort.share", value=share_text(ctx, entry)))
    overall = ctx.model["share"]["overall"]
    if overall["share"] is not None:
        lede.append(t("cohort.overall", value=share_text(ctx, overall)))
    caption = t("cohort.chart_caption", dimension=t(f"cohorts.noun_{dimension}"), label=label)
    return f"""
<section class="opening" aria-labelledby="g-title">
  <p class="eyebrow"><a href="{ctx.href("cohorts")}">{t("cohorts.title")}</a> · {t(f"cohorts.dim_{dimension}")}</p>
  <h1 id="g-title">{label}</h1>
  <p class="lede">{" ".join(lede)}</p>
</section>
{figure(ctx, dimension, "g-chart", highlight=key, caption=caption)}
<section aria-labelledby="c-{dimension}">
  <h2 id="c-{dimension}">{t("cohort.table_title", dimension=t(f"cohorts.noun_{dimension}"))}</h2>
  {table(ctx, dimension, highlight=key)}
</section>
"""


def instances(document: dict) -> list[str]:
    """One cohort page per share group."""
    return [f"{d}-{row['key']}" for d, groups in document["share"]["groups"].items() for row in groups]
