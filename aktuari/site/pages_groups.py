"""Findings pages: the index and one page per finding (PRD S4, K9; the share rule of ADR 0016).

A finding page states the two shares with their intervals and sizes, draws the dimension's share chart with both groups
singled out, and says exactly what was asked and how it was tested."""

from __future__ import annotations

from aktuari import config
from aktuari.site import pages_cohorts, pages_receipts
from aktuari.site.context import DATA_ANCHOR, FATE_ANCHOR, Context
from aktuari.site.fmt import esc, integer, p_value, percent, percent_range, points, statistic


def _finding(ctx: Context) -> dict:
    return next(f for f in ctx.model["findings"] if f["id"] == ctx.slug)


def _names(ctx: Context, finding: dict, marked: bool = False) -> tuple[str, str]:
    """The two group labels; `marked` wraps each in `data-name` so a digit in a label (a quarter, "Sample chain 1")
    is read as part of a name, not a published number (tools/receipt_links.py)."""
    a, b = (ctx.group_label(finding["dimension"], side) for side in finding["groups"])
    if marked:
        return f"<span data-name>{a}</span>", f"<span data-name>{b}</span>"
    return a, b


def _heading(ctx: Context, finding: dict, marked: bool = False) -> str:
    a, b = _names(ctx, finding, marked)
    return ctx.t("finding.title", a=a, b=b)


def finding_title(ctx: Context) -> str:
    return _heading(ctx, _finding(ctx))


def _rule_values(ctx: Context) -> dict:
    rule = config.get(ctx.cfg, "findings")
    return {
        "n": integer(rule["min_n_per_group"]),
        "d": rule["min_diff_points"],
        "per": rule["max_per_group"],
        "max": rule["max_count"],
    }


def year_title(ctx: Context, found: dict, marked: bool = False, linked: bool = True) -> str:
    """'Ethereum 14.2% against No token platform 4.0%: active today, of the assets added in 2022'. Numbers are linked
    unless `linked` is false: a card title is itself a link, and links must not nest."""
    a, b = found["groups"]
    num = ctx.num if linked else esc
    name_a, name_b = (ctx.group_label(found["dimension"], side) for side in found["groups"])
    if marked:
        name_a, name_b = f"<span data-name>{name_a}</span>", f"<span data-name>{name_b}</span>"
    return ctx.t(
        "findings.year_card_title",
        a=name_a,
        b=name_b,
        sa=num(percent(a["share"])),
        sb=num(percent(b["share"])),
        year=num(str(found["year"])),
    )


def _year_line(ctx: Context, found: dict, plain: bool = False) -> str:
    """The card text; `plain` (home page) leaves out the intervals and the test, which the findings page states."""
    a, b = found["groups"]
    name_a, name_b = (f"<span data-name>{ctx.group_label(found['dimension'], side)}</span>" for side in (a, b))
    return ctx.t(
        "findings.year_card_plain" if plain else "findings.year_card",
        a=name_a,
        ka=ctx.num(integer(a["active"])),
        na=ctx.num(integer(a["n"])),
        sa=ctx.num(percent(a["share"])),
        ca=ctx.num(percent_range(a["lower"], a["upper"])),
        b=name_b,
        kb=ctx.num(integer(b["active"])),
        nb=ctx.num(integer(b["n"])),
        sb=ctx.num(percent(b["share"])),
        cb=ctx.num(percent_range(b["lower"], b["upper"])),
        d=ctx.num(points(found["diff_points"])),
        stat=ctx.num(statistic(found["test"]["statistic"])),
        p=ctx.num(p_value(found["test"]["p"])),
    )


def year_cards(ctx: Context, limit: int | None = None, plain: bool = False) -> str:
    """The findings within one year added (ADR 0029) and the fate finding, as cards; the rule while there are none."""
    found = ctx.model["year_findings"]["findings"]
    found = found[:limit] if limit else found
    cards = [
        f'<li class="card" id="y-{f["id"]}"><a href="{ctx.href("findings", anchor="y-" + f["id"])}">'
        f"{year_title(ctx, f, linked=False)}</a><p>{_year_line(ctx, f, plain)}</p></li>"
        for f in found
    ]
    fate_card = _fate_card(ctx)
    if not cards and not fate_card:
        return f"<p>{ctx.t('findings.year_none')}</p>"
    none = "" if cards else f"<p>{ctx.t('findings.year_none')}</p>"
    return f'{none}<ol class="cards">{"".join(cards)}{fate_card}</ol>'


def label_values(ctx: Context) -> dict:
    """The label era numbers (aktuari.site.pages_cohorts.era) the label sections state."""
    facts = pages_cohorts.era(ctx)
    return {"year": facts["year"], "before": facts["inactive_before"], "inactive": facts["inactive"]}


def finding_cards(ctx: Context, limit: int | None = None) -> str:
    """The inactive-share findings (ADR 0016) as short cards, or the selection rule while there are none."""
    t = ctx.t
    found = ctx.model["findings"][:limit] if limit else ctx.model["findings"]
    if not found:
        return f"<p>{t('findings.none', **_rule_values(ctx))}</p>"
    cards = []
    for finding in found:
        a, b = finding["groups"]
        href = ctx.href("finding", slug=finding["id"])
        line = t(
            "findings.card",
            sa=ctx.num(percent(a["share"])),
            sb=ctx.num(percent(b["share"])),
            d=ctx.num(points(finding["diff_points"])),
        )
        cards.append(f'<li class="card"><a href="{href}">{_heading(ctx, finding)}</a><p>{line}</p></li>')
    return f'<ol class="cards">{"".join(cards)}</ol>'


def _fate_card(ctx: Context) -> str:
    """The fate finding (PRD K9; aktuari.fate.finding) as one more card, linking to its row on the fate page."""
    row = ctx.model.get("fate_finding")
    if not row:
        return ""
    t, n = ctx.t, row["n"]
    href = ctx.href("fate", anchor=FATE_ANCHOR)
    line = t(
        "findings.fate_card",
        inactive=ctx.num(integer(row["inactive"])),
        n=ctx.num(integer(n)),
        top=row["top"],
        date=ctx.num(row["date"]),
        other=ctx.num(integer(row["untracked"] + row["unknown"])),
        still=ctx.num(integer(row["still_top"])),
    )
    title = t("findings.fate_title", top=row["top"], date=row["date"])
    return f'<li class="card"><a href="{href}">{title}</a><p>{line}</p></li>'


def findings(ctx: Context) -> str:
    t, rule = ctx.t, _rule_values(ctx)
    section = ctx.model["year_findings"]
    year = section["excluded_year"]
    year_rule = t(
        "findings.year_rule",
        **rule,
        year=str(year) if year is not None else "-",
        pairs=ctx.num(integer(section["pairs_checked"])),
    )
    return f"""
<section class="opening" aria-labelledby="f-title">
  <h1 id="f-title">{t("findings.title")}</h1>
  <p class="lede">{year_rule}</p>
</section>
<section aria-labelledby="f-list">
  <h2 id="f-list">{t("findings.year_list_title")}</h2>
  {year_cards(ctx)}
  <p class="caption">{t("findings.fate_rule", n=integer(config.get(ctx.cfg, "findings.fate_min_n")))}</p>
</section>
<section aria-labelledby="f-label">
  <h2 id="f-label">{t("findings.label_title", year=label_values(ctx)["year"])}</h2>
  <p>{t("findings.label_text", **label_values(ctx))}</p>
  <p>{t("findings.rule", **rule)}</p>
  {finding_cards(ctx)}
</section>
"""


def finding(ctx: Context) -> str:
    t = ctx.t
    found = _finding(ctx)
    a, b = found["groups"]
    name_a, name_b = _names(ctx, found, marked=True)
    dimension = found["dimension"]
    statement = t(
        "finding.statement",
        sa=ctx.num(percent(a["share"])),
        ca=ctx.num(percent_range(a["lower"], a["upper"])),
        na=ctx.num(integer(a["n"])),
        a=name_a,
        sb=ctx.num(percent(b["share"])),
        cb=ctx.num(percent_range(b["lower"], b["upper"])),
        nb=ctx.num(integer(b["n"])),
        b=name_b,
        d=ctx.num(points(found["diff_points"])),
        date=ctx.num(ctx.model["snapshot_at"][:10]),
    )
    test = found["test"]
    question = t("finding.question", dimension=t(f"cohorts.noun_{dimension}"), a=name_a, b=name_b)
    test_text = t(
        "finding.test",
        stat=ctx.num(statistic(test["statistic"])),
        df=ctx.num(str(test["df"])),
        p=ctx.num(p_value(test["p"])),
    )
    links = " · ".join(
        f'<a href="{ctx.href("cohort", slug=f"{dimension}-{side['key']}")}">{name}</a>'
        for side, name in ((a, name_a), (b, name_b))
    )
    receipts = f' · <a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("finding.chart_receipts")}</a>'
    era = t("finding.era_text", **pages_cohorts.era(ctx, linked_year=True))
    chart = pages_cohorts.figure(ctx, dimension, "d-chart", highlight=(a["key"], b["key"]), source=receipts)
    return f"""
<section class="opening" aria-labelledby="d-title">
  <p class="eyebrow"><a href="{ctx.href("findings")}">{t("findings.title")}</a> · {t(f"cohorts.dim_{dimension}")}</p>
  <h1 id="d-title">{_heading(ctx, found, marked=True)}</h1>
  <p class="lede">{statement}</p>
</section>
{chart}
<section aria-labelledby="d-terms">
  <h2 id="d-terms">{t("finding.terms_title")}</h2>
  <dl class="defs">
    <div><dt>{t("finding.question_term")}</dt><dd>{question}</dd></div>
    <div><dt>{t("finding.test_term")}</dt><dd>{test_text}</dd></div>
    <div><dt>{t("finding.era_term")}</dt><dd>{era}</dd></div>
    <div><dt>{t("finding.sources_term")}</dt><dd>{pages_receipts.sources(ctx)}</dd></div>
    <div><dt>{t("finding.groups_term")}</dt><dd>{links}</dd></div>
    <div><dt>{t("finding.rule_term")}</dt><dd><a href="{ctx.href("findings")}">{t("finding.rule_link")}</a></dd></div>
  </dl>
</section>
<section class="prose">{ctx.optional_content(f"findings/{found['id']}")}</section>
"""
