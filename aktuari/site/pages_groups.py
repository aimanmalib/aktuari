"""Group pages: the cohort index, one page per group, the findings index and one page per finding (PRD S4, K9)."""

from __future__ import annotations

from aktuari import config
from aktuari.cohorts import DIMENSIONS
from aktuari.site import chart
from aktuari.site.context import DATA_ANCHOR, DOWNLOADS, Context
from aktuari.site.figure import figure, labels
from aktuari.site.fmt import esc, integer, months, p_value, percent, percent_range, points, statistic


def _split(slug: str) -> tuple[str, str]:
    dimension, _, key = slug.partition("-")
    return dimension, key


def _horizon(curve: dict, at: int) -> dict | None:
    return next((r for r in curve["table"] if r["months"] == at), None)


def _first_horizon(ctx: Context) -> int:
    return config.get(ctx.cfg, "definitions.horizons_months")[0]


def _source(ctx: Context) -> str:
    return f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{ctx.t("home.table_link")}</a>'


def _test_line(ctx: Context, key: str, test: dict | None, **values) -> str:
    if test is None:
        return ""
    stat, p = ctx.num(statistic(test["statistic"])), ctx.num(p_value(test["p"]))
    return f'<p class="test">{ctx.t(key, stat=stat, df=test["df"], p=p, **values)}</p>'


def cohorts(ctx: Context) -> str:
    t = ctx.t
    at = _first_horizon(ctx)
    min_n = integer(config.get(ctx.cfg, "definitions.min_n_per_curve"))
    sections = []
    for dimension in DIMENSIONS:
        summary = ctx.model["groups"][dimension]
        rows = "".join(_index_row(ctx, dimension, entry, at) for entry in summary["groups"])
        drawn = sum(1 for e in summary["groups"] if e["curve"] is not None)
        sections.append(f"""
<section aria-labelledby="c-{dimension}">
  <h2 id="c-{dimension}">{t(f"cohorts.dim_{dimension}")}</h2>
  <p>{t(f"cohorts.dim_{dimension}_text")}</p>
  <div class="scroll" tabindex="0" role="region" aria-labelledby="c-{dimension}">
  <table class="groups" aria-describedby="c-{dimension}-note">
  <thead><tr><th scope="col">{t("cohorts.col_group")}</th><th scope="col">{t("cohorts.col_n")}</th>
  <th scope="col" class="opt">{t("cohorts.col_inactive")}</th><th scope="col">{t("cohorts.col_at", months=at)}</th>
  <th scope="col">{t("cohorts.col_median")}</th></tr></thead>
  <tbody>{rows}</tbody></table></div>
  <p class="caption" id="c-{dimension}-note">{t("cohorts.table_caption", link=_source(ctx))}</p>
  {_test_line(ctx, "cohorts.test", summary["test"], k=drawn)}
</section>""")
    return f"""
<section class="opening" aria-labelledby="c-title">
  <h1 id="c-title">{t("cohorts.title")}</h1>
  <p class="lede">{t("cohorts.lede", n=min_n)}</p>
</section>
{"".join(sections)}
<p class="downloads">{t("cohorts.download", link=f'<a href="/{DOWNLOADS}curves.csv" download>curves.csv</a>')}</p>
"""


def _index_row(ctx: Context, dimension: str, entry: dict, at: int) -> str:
    label = ctx.group_label(dimension, entry)
    link = f'<a href="{ctx.href("cohort", slug=f"{dimension}-{entry['key']}")}">{label}</a>'
    curve = entry["curve"]
    row = _horizon(curve, at) if curve else None
    if row:
        share = f"{percent(row['survival'])} <small>{percent_range(row['lower'], row['upper'])}</small>"
    else:
        share = f'<span class="muted">{ctx.t("cohorts.not_drawn")}</span>'
    median = curve["median"][0] if curve else None
    return (
        f'<tr><th scope="row">{link}</th><td>{integer(entry["n"])}</td><td class="opt">{integer(entry["events"])}</td>'
        f"<td>{share}</td><td>{'–' if median is None else months(median)}</td></tr>"
    )


def cohort_title(ctx: Context) -> str:
    dimension, key = _split(ctx.slug)
    return ctx.t(
        "cohort.title",
        dimension=ctx.t(f"cohorts.dim_{dimension}"),
        label=ctx.group_label(dimension, ctx.group(dimension, key)),
    )


def cohort(ctx: Context) -> str:
    t = ctx.t
    dimension, key = _split(ctx.slug)
    entry = ctx.group(dimension, key)
    label = ctx.group_label(dimension, entry)
    curve = entry["curve"]
    lede = [t("cohort.lede", n=ctx.num(integer(entry["n"])), inactive=ctx.num(integer(entry["events"])))]
    if curve is None:
        lede.append(t("cohort.not_drawn", min=integer(config.get(ctx.cfg, "definitions.min_n_per_curve"))))
        body = ""
    else:
        median, lower, upper = curve["median"]
        if median is None:
            lede.append(t("home.lede_no_median", max=ctx.num(months(curve["max_months"]))))
        else:
            lower_text = "–" if lower is None else months(lower)
            upper_text = "–" if upper is None else months(upper)
            lede.append(
                t(
                    "home.lede_median",
                    median=ctx.num(months(median)),
                    lower=ctx.num(lower_text),
                    upper=ctx.num(upper_text),
                )
            )
        caption = t("cohort.chart_caption", label=label)
        body = figure(ctx, curve, "group", caption, "cohort.table_caption")
        body += _test_line(ctx, "cohort.vs_rest", entry["vs_rest"], label=label)
    summary = ctx.model["groups"][dimension]
    drawn = sum(1 for e in summary["groups"] if e["curve"] is not None)
    body += _test_line(ctx, "cohorts.test", summary["test"], k=drawn)
    siblings = "".join(
        f'<li><a href="{ctx.href("cohort", slug=f"{dimension}-{e['key']}")}"'
        f"{' aria-current="page"' if e['key'] == key else ''}>{ctx.group_label(dimension, e)}</a></li>"
        for e in summary["groups"]
    )
    return f"""
<section class="opening" aria-labelledby="g-title">
  <p class="eyebrow"><a href="{ctx.href("cohorts")}">{t("cohorts.title")}</a> · {t(f"cohorts.dim_{dimension}")}</p>
  <h1 id="g-title">{label}</h1>
  <p class="lede">{" ".join(lede)}</p>
</section>
{body}
<nav class="siblings" aria-labelledby="g-siblings">
  <h2 id="g-siblings">{t("cohort.siblings", dimension=t(f"cohorts.noun_{dimension}"))}</h2>
  <ul>{siblings}</ul>
</nav>
"""


def _finding(ctx: Context) -> dict:
    return next(f for f in ctx.model["findings"] if f["id"] == ctx.slug)


def _names(ctx: Context, finding: dict) -> tuple[str, str]:
    a, b = finding["groups"]
    return ctx.group_label(finding["dimension"], a), ctx.group_label(finding["dimension"], b)


def finding_title(ctx: Context) -> str:
    finding = _finding(ctx)
    a, b = _names(ctx, finding)
    return ctx.t("finding.title", a=a, b=b, months=finding["months"])


def finding_cards(ctx: Context, limit: int | None = None) -> str:
    """Findings as a list of short cards, or the selection rule while there are none."""
    t = ctx.t
    found = ctx.model["findings"][:limit] if limit else ctx.model["findings"]
    if not found:
        rule = config.get(ctx.cfg, "findings")
        return f"<p>{t('findings.none', n=integer(rule['min_n_per_group']), d=rule['min_diff_points_12m'])}</p>"
    cards = []
    for finding in found:
        a, b = finding["groups"]
        name_a, name_b = _names(ctx, finding)
        href = ctx.href("finding", slug=finding["id"])
        heading = t("finding.title", a=name_a, b=name_b, months=finding["months"])
        line = t(
            "findings.card",
            sa=ctx.num(percent(a["survival"])),
            sb=ctx.num(percent(b["survival"])),
            d=ctx.num(points(finding["diff_points"])),
            months=finding["months"],
        )
        cards.append(f'<li class="card"><a href="{href}">{heading}</a><p>{line}</p></li>')
    return f'<ol class="cards">{"".join(cards)}</ol>'


def findings(ctx: Context) -> str:
    t = ctx.t
    rule = config.get(ctx.cfg, "findings")
    lede = t("findings.rule", n=integer(rule["min_n_per_group"]), d=rule["min_diff_points_12m"], max=rule["max_count"])
    return f"""
<section class="opening" aria-labelledby="f-title">
  <h1 id="f-title">{t("findings.title")}</h1>
  <p class="lede">{lede}</p>
</section>
<section aria-labelledby="f-list">
  <h2 id="f-list">{t("findings.list_title")}</h2>
  {finding_cards(ctx)}
</section>
"""


def finding(ctx: Context) -> str:
    t = ctx.t
    found = _finding(ctx)
    a, b = found["groups"]
    name_a, name_b = _names(ctx, found)
    dimension, at = found["dimension"], found["months"]
    statement = t(
        "finding.statement",
        months=at,
        sa=ctx.num(percent(a["survival"])),
        ca=ctx.num(percent_range(a["lower"], a["upper"])),
        na=ctx.num(integer(a["n"])),
        a=name_a,
        sb=ctx.num(percent(b["survival"])),
        cb=ctx.num(percent_range(b["lower"], b["upper"])),
        nb=ctx.num(integer(b["n"])),
        b=name_b,
        d=ctx.num(points(found["diff_points"])),
    )
    test = found["logrank"]
    question = t("finding.question", dimension=t(f"cohorts.noun_{dimension}"), a=name_a, b=name_b, months=at)
    test_text = t(
        "finding.test", stat=ctx.num(statistic(test["statistic"])), df=test["df"], p=ctx.num(p_value(test["p"]))
    )
    longest = max(ctx.group(dimension, side["key"])["curve"]["max_months"] for side in (a, b))
    multiples = "".join(_small_plate(ctx, dimension, side, longest) for side in (a, b))
    return f"""
<section class="opening" aria-labelledby="d-title">
  <p class="eyebrow"><a href="{ctx.href("findings")}">{t("findings.title")}</a> · {t(f"cohorts.dim_{dimension}")}</p>
  <h1 id="d-title">{finding_title(ctx)}</h1>
  <p class="lede">{statement}</p>
</section>
<div class="multiples">{multiples}</div>
<section aria-labelledby="d-terms">
  <h2 id="d-terms">{t("finding.terms_title")}</h2>
  <dl class="defs">
    <div><dt>{t("finding.question_term")}</dt><dd>{question}</dd></div>
    <div><dt>{t("finding.test_term")}</dt><dd>{test_text}</dd></div>
    <div><dt>{t("finding.rule_term")}</dt><dd><a href="{ctx.href("findings")}">{t("finding.rule_link")}</a></dd></div>
  </dl>
</section>
<section class="prose">{ctx.optional_content(f"findings/{found['id']}")}</section>
"""


def _small_plate(ctx: Context, dimension: str, side: dict, max_months: float) -> str:
    entry = ctx.group(dimension, side["key"])
    label = ctx.group_label(dimension, entry)
    tick = config.get(ctx.cfg, "site.chart_tick_months.narrow")
    svg = chart.render(entry["curve"], "narrow", tick, labels(ctx), f"m-{esc(side['key'])}", max_months)
    href = ctx.href("cohort", slug=f"{dimension}-{side['key']}")
    return (
        f'<figure class="plate small"><figcaption><a href="{href}">{label}</a> · '
        f"n = {ctx.num(integer(side['n']))}</figcaption>"
        f'<div class="plate-art">{svg}</div></figure>'
    )
