"""Findings pages: the index and one page per finding, with small survival charts side by side (PRD S4, K9).

The cohort pages moved to aktuari.site.pages_cohorts when the headline became the inactive share (ADR 0004)."""

from __future__ import annotations

from aktuari import config
from aktuari.site import chart
from aktuari.site.context import Context
from aktuari.site.fmt import esc, integer, p_value, percent, percent_range, points, statistic


def labels(ctx: Context) -> dict[str, str]:
    """Escaped text for a survival chart (aktuari.site.chart)."""
    t = ctx.t
    return {
        "title": t("home.chart_title"),
        "desc": t("home.chart_desc"),
        "axis_x": t("home.axis_x"),
        "at": t("home.chart_at", s="{s}", m="{m}"),
        "median": t("home.chart_median", m="{m}"),
    }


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
