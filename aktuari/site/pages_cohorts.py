"""Share pages (ADR 0004, 0013, 0044): the share active out of every listed status by year added, tag and chain, then
the share inactive on CoinMarketCap by quarter added, primary tag and chain. The cohort index, one page per group, and
the chart and table the home and asset pages reuse."""

from __future__ import annotations

from aktuari import config
from aktuari.cohorts import DIMENSIONS
from aktuari.site import bars, sharechart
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


def _census_years(ctx: Context, drawn_only: bool) -> list[dict]:
    """Census rows per year added with `label`, the counts by status, `n` and a hover `title`. `drawn_only` keeps the
    years large enough for a share (census.min_n_per_year), the ones the chart draws."""
    out = []
    for row in ctx.model["census"]["years"]:
        if drawn_only and row["share"] is None:
            continue
        counts = {s: integer(v) for s, v in row["by_status"].items()}
        title = ctx.t("census.bar_title", year=row["year"], n=integer(row["n"]), **counts)
        label = str(row["year"])
        out.append(
            {**row["by_status"], "label": label, "n": row["n"], "count": integer(row["n"]), "title": title, "row": row}
        )
    return out


def census_figure(ctx: Context, chart_id: str, caption: str = "") -> str:
    """Every listed asset by year added as stacked bars (active, inactive, untracked), with a legend."""
    t, section = ctx.t, ctx.model.get("census")
    data = _census_years(ctx, drawn_only=True) if section else []
    if not data:
        return ""
    title, desc = t("census.chart_title"), t("census.chart_desc", min=integer(section["min_n"]))
    svgs = "".join(
        bars.render(data, kind, title, desc, f"{chart_id}-{kind}", bars.CENSUS_SEGMENTS, note="count")
        for kind in bars.SHAPES
    )
    legend = "".join(
        f'<li><span class="swatch swatch-{name}" aria-hidden="true"></span>{t(f"census.legend_{name}")}</li>'
        for name, _ in bars.CENSUS_SEGMENTS
    )
    return f"""
<figure class="plate census-plate">
  <figcaption>{caption or title}</figcaption>
  <ul class="legend">{legend}</ul>
  <div class="plate-art">{svgs}</div>
</figure>"""


def era(ctx: Context, linked_year: bool = False) -> dict[str, str]:
    """The era facts the census caption states: inactive assets added before census.era_year and untracked ones
    added in or after it, each out of its status total, as formatted numbers. `linked_year` links the year too, for
    pages where every number must link to the receipts (findings, PRD H6)."""
    section, year = ctx.model["census"], config.get(ctx.cfg, "census.era_year")
    before = sum(r["by_status"]["inactive"] for r in section["years"] if r["year"] < year)
    since = sum(r["by_status"]["untracked"] for r in section["years"] if r["year"] >= year)
    total = section["overall"]["by_status"]
    return {
        "year": ctx.num(str(year)) if linked_year else str(year),
        "inactive_before": ctx.num(integer(before)),
        "inactive": ctx.num(integer(total["inactive"])),
        "untracked_since": ctx.num(integer(since)),
        "untracked": ctx.num(integer(total["untracked"])),
    }


def _fate_bridge(ctx: Context) -> str:
    """One sentence on the top 100 of census.fate_bridge_date, linked to the fate table; empty when that date is not
    in the model."""
    date = config.get(ctx.cfg, "census.fate_bridge_date")
    table = ctx.model.get("fate") or {}
    row = next((r for r in table.get("rows", []) if r["date"] == date), None)
    if row is None or "fate" not in ctx.built:
        return ""
    link = f'<a href="{ctx.href("fate")}">{ctx.t("census.fate_link")}</a>'
    other = integer(row["untracked"] + row["unknown"])
    return ctx.t(
        "census.fate_bridge", date=date, n=integer(row["n"]), inactive=integer(row["inactive"]), other=other, link=link
    )


def census_table(ctx: Context) -> str:
    t = ctx.t
    body = []
    for row in _census_years(ctx, drawn_only=False):
        raw = row["row"]
        if raw["share"] is None:
            share = f'<span class="muted">{t("share.too_few")}</span>'
        else:
            share = f"{percent(raw['share'])} <small>{percent_range(raw['lower'], raw['upper'])}</small>"
        cells = "".join(f"<td>{integer(raw['by_status'][s])}</td>" for s in ("active", "inactive", "untracked"))
        total = f'<td class="opt">{integer(raw["n"])}</td>'
        body.append(f'<tr><th scope="row">{raw["year"]}</th>{total}{cells}<td>{share}</td></tr>')
    source = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("home.table_link")}</a>'
    # Phones drop the total (the three counts add up to it) and keep the status counts and the share.
    optional = {"n": ' class="opt"'}
    head = "".join(
        f'<th scope="col"{optional.get(k, "")}>{t("census.col_" + k)}</th>'
        for k in ("year", "n", "active", "inactive", "untracked", "share")
    )
    return f"""<div class="scroll" tabindex="0" role="region" aria-labelledby="c-census">
  <table class="groups census-table" aria-describedby="c-census-note">
  <thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>
  <p class="caption" id="c-census-note">{t("census.table_caption", link=source)}</p>"""


def census_section(ctx: Context) -> str:
    """The /kohort/ opening section: every listed asset by year added under all three statuses."""
    section = ctx.model.get("census")
    if not section:
        return ""
    t, overall = ctx.t, section["overall"]
    counts = {s: ctx.census_num(integer(v)) for s, v in overall["by_status"].items()}
    return f"""
<section aria-labelledby="c-census">
  <h2 id="c-census">{t("census.title")}</h2>
  <p>{t("census.text", n=ctx.census_num(integer(overall["n"])), **counts, share=share_text(ctx, overall))}</p>
  {census_figure(ctx, "c-census-chart")}
  <p class="caption">{t("census.era", **era(ctx))} {_fate_bridge(ctx)}</p>
  {census_table(ctx)}
</section>"""


def _active_rows(ctx: Context, dimension: str) -> list[dict]:
    """Census rows (active out of every listed status) for 'year', 'tag' or 'chain', each with its display label."""
    census = ctx.model["census"]
    if dimension == "year":
        return [
            {**r, "key": str(r["year"]), "label": str(r["year"])} for r in census["years"] if r["share"] is not None
        ]
    return [{**r, "label": ctx.group_label(dimension, r)} for r in census.get("groups", {}).get(dimension, [])]


def _active_figure(ctx: Context, dimension: str, data: list[dict]) -> str:
    t = ctx.t
    words = {
        "title": t(f"active.chart_{dimension}"),
        "desc": t(f"active.chart_{dimension}_desc"),
        "mark": t("active.mark", label="{label}", share="{share}", ci="{ci}", n="{n}"),
        "too_few": t("share.mark_few", label="{label}", n="{n}"),
        "few": t("share.few", n="{n}"),
        "overall": t("active.overall_line", share="{share}"),
    }
    overall = ctx.model["census"]["overall"]["share"]
    cid = f"c-active-{dimension}"
    svgs = "".join(sharechart.ladder(data, kind, words, f"{cid}-{kind}", overall) for kind in sharechart.FONT)
    return f"""
<figure class="plate share-plate" id="{cid}">
  <figcaption>{words["title"]}</figcaption>
  <div class="plate-art">{svgs}</div>
</figure>"""


def _active_table(ctx: Context, dimensions: tuple[str, ...]) -> str:
    t = ctx.t
    groups = []
    for dimension in dimensions:
        body = [f'<tr class="group-head"><th scope="rowgroup" colspan="4">{t(f"cohorts.dim_{dimension}")}</th></tr>']
        for row in _active_rows(ctx, dimension):
            if row["share"] is None:
                share = f'<span class="muted">{t("share.too_few")}</span>'
            else:
                share = f"{percent(row['share'])} <small>{percent_range(row['lower'], row['upper'])}</small>"
            body.append(
                f'<tr><th scope="row">{row["label"]}</th><td>{integer(row["n"])}</td>'
                f'<td class="opt">{integer(row["active"])}</td><td>{share}</td></tr>'
            )
        groups.append(f"<tbody>{''.join(body)}</tbody>")
    source = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("home.table_link")}</a>'
    head = (
        f'<th scope="col">{t("cohorts.col_group")}</th><th scope="col">{t("cohorts.col_n")}</th>'
        f'<th scope="col" class="opt">{t("active.col_active")}</th><th scope="col">{t("active.col_share")}</th>'
    )
    return f"""<div class="scroll" tabindex="0" role="region" aria-labelledby="c-active-share">
  <table class="groups" aria-describedby="c-active-note">
  <thead><tr>{head}</tr></thead>{"".join(groups)}</table></div>
  <p class="caption" id="c-active-note">{t("active.table_caption", link=source)}</p>"""


def active_section(ctx: Context) -> str:
    """The /kohort/ opening section (ADR 0044): the share active out of every listed status, by year added, primary
    tag and chain. Empty for a model without census groups."""
    census = ctx.model.get("census") or {}
    if not census.get("groups"):
        return ""
    t, overall = ctx.t, census["overall"]
    dimensions = tuple(d for d in DIMENSIONS if d in census["groups"])
    figures = "".join(_active_figure(ctx, d, rows) for d in ("year", *dimensions) if (rows := _active_rows(ctx, d)))
    text = t("active.text", n=ctx.census_num(integer(overall["n"])), share=share_text(ctx, overall))
    return f"""
<section aria-labelledby="c-active-share">
  <h2 id="c-active-share">{t("active.title")}</h2>
  <p>{text}</p>
  {figures}
  {_active_table(ctx, dimensions)}
</section>"""


def cohorts(ctx: Context) -> str:
    t = ctx.t
    sections = []
    note = f"<p>{t('cohorts.inactive_note', **era(ctx))}</p>" if ctx.model.get("census") else ""
    for dimension in DIMENSIONS:
        sections.append(f"""
<section aria-labelledby="c-{dimension}">
  <h2 id="c-{dimension}">{t(f"cohorts.dim_{dimension}")}</h2>
  {note if dimension == "quarter" else ""}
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
{active_section(ctx)}
{census_section(ctx)}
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
