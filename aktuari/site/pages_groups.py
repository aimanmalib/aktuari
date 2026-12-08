"""Findings pages: the index and one page per finding (PRD S4, K9; the share rule of ADR 0016).

A finding page states the two shares with their intervals and sizes, draws the dimension's share chart with both groups
singled out, and says exactly what was asked and how it was tested."""

from __future__ import annotations

from aktuari import config
from aktuari.site import pages_cohorts, pages_lifetable, pages_receipts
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


def year_cards(
    ctx: Context, limit: int | None = None, plain: bool = False, dimensions: tuple | None = None, fate: bool = True
) -> str:
    """The findings within one year added (ADR 0029) of `dimensions` (all when None) and, when `fate`, the fate
    finding, as cards; the rule while there are none."""
    found = [f for f in ctx.model["year_findings"]["findings"] if dimensions is None or f["dimension"] in dimensions]
    found = found[:limit] if limit else found
    cards = [
        f'<li class="card" id="y-{f["id"]}"><a href="{ctx.href("findings", anchor="y-" + f["id"])}">'
        f"{year_title(ctx, f, linked=False)}</a><p>{_year_line(ctx, f, plain)}</p></li>"
        for f in found
    ]
    fate_card = _fate_card(ctx) if fate else ""
    if not cards and not fate_card:
        return f"<p>{ctx.t('findings.year_none')}</p>"
    none = "" if cards else f"<p>{ctx.t('findings.year_none')}</p>"
    return f'{none}<ol class="cards">{"".join(cards)}{fate_card}</ol>'


def life_findings(ctx: Context) -> list[dict]:
    """The chains compared within one entry year of the life table that pass its rule (ADR 0031); none without one."""
    return ctx.life.doc["chains"]["findings"] if ctx.life is not None else []


def life_title(ctx: Context, pair: dict) -> str:
    high, low = sorted((pair["a"], pair["b"]), key=lambda side: -side["s"])
    per = config.get(ctx.cfg, "life_table.per")
    return ctx.t(
        "findings.life_card_title",
        high=pages_lifetable.chain_label(ctx, high["group"]),
        high_per=integer(round(high["s"] * per)),
        low=pages_lifetable.chain_label(ctx, low["group"]),
        low_per=integer(round(low["s"] * per)),
        per=integer(per),
        years=pages_lifetable.years_text(ctx, pair["months"]),
        year=esc(pair["year"]),
    )


def life_cards(ctx: Context, limit: int | None = None, start: int = 0) -> str:
    """The life-table chain findings from `start`, then the fate finding (ADR 0037: these lead the findings), as
    cards."""
    found = life_findings(ctx)[start:]
    found = found[:limit] if limit else found
    href = ctx.href("lifetable", anchor="l-chains")
    cards = [
        f'<li class="card"><a href="{href}">{life_title(ctx, pair)}</a>'
        f"<p>{pages_lifetable.finding_text(ctx, pair)}</p></li>"
        for pair in found
    ]
    return f'<ol class="cards">{"".join(cards)}{_fate_card(ctx)}</ol>'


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


def home_cards(ctx: Context, limit: int) -> str:
    """Under the first life-table chain finding, which titles the band, the next ones and the fate finding (ADR
    0037); the year findings without a life table."""
    return life_cards(ctx, limit, start=1) if life_findings(ctx) else year_cards(ctx, limit, plain=True)


def _coverage_cell(ctx: Context, cell: dict, floor: int) -> str:
    if cell["n"] < max(1, floor):
        return f"<td>- <small>{integer(cell['n'])}</small></td>"
    return f"<td>{ctx.census_num(percent(cell['tagged'] / cell['n']))} <small>{integer(cell['n'])}</small></td>"


def tag_section(ctx: Context) -> str:
    """How far the listed tags cover each status (ADR 0037), then the tag pairs that pass the rule, under that
    caveat."""
    t, coverage = ctx.t, ctx.model["year_findings"].get("tag_coverage")
    cards = year_cards(ctx, dimensions=("tag",), fate=False)
    if not coverage:
        return f"<p>{t('findings.tags_caveat')}</p>{cards}"
    statuses = coverage["statuses"]
    values = {"tags": ctx.num(integer(coverage["tags"])), "date": ctx.num(ctx.model["snapshot_at"][:10])}
    for status, cell in statuses.items():
        values[f"{status}_n"] = ctx.census_num(integer(cell["n"]))
        values[f"{status}_k"] = ctx.census_num(integer(cell["tagged"]))
        values[f"{status}_s"] = ctx.census_num(percent(cell["tagged"] / cell["n"]) if cell["n"] else "-")
    floor = config.get(ctx.cfg, "census.min_n_per_year")
    head = "".join(f'<th scope="col">{t(f"census.col_{s}")}</th>' for s in statuses)
    rows = [(t("findings.tags_all_years"), statuses)] + [(str(r["year"]), r["statuses"]) for r in coverage["years"]]
    body = "".join(
        f'<tr><th scope="row">{esc(label)}</th>{"".join(_coverage_cell(ctx, c, floor) for c in cells.values())}</tr>'
        for label, cells in rows
    )
    return f"""<p>{t("findings.tags_text", **values)}</p>
  <div class="scroll" tabindex="0" role="region" aria-labelledby="f-tags">
  <table class="groups"><caption>{t("findings.tags_table_caption", n=integer(floor))}</caption>
  <thead><tr><th scope="col">{t("findings.tags_col_year")}</th>{head}</tr></thead><tbody>{body}</tbody></table></div>
  <p>{t("findings.tags_caveat")}</p>
  {cards}"""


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
    life, fate = "", t("findings.fate_rule", n=integer(config.get(ctx.cfg, "findings.fate_min_n")))
    if ctx.life is not None:
        life = f"""
<section aria-labelledby="f-life">
  <h2 id="f-life">{t("findings.life_title")}</h2>
  {life_cards(ctx)}
  <p class="caption">{t("findings.life_rule")} {fate}</p>
</section>"""
    chains = tuple(d for d in config.get(ctx.cfg, "year_findings.dimensions") if d != "tag")
    fate_rule = "" if life else f'<p class="caption">{fate}</p>'
    return f"""
<section class="opening" aria-labelledby="f-title">
  <h1 id="f-title">{t("findings.title")}</h1>
  <p class="lede">{t("findings.lede")}</p>
</section>{life}
<section aria-labelledby="f-list">
  <h2 id="f-list">{t("findings.year_list_title")}</h2>
  <p>{year_rule}</p>
  {year_cards(ctx, dimensions=chains, fate=not life)}
  {fate_rule}
</section>
<section aria-labelledby="f-tags">
  <h2 id="f-tags">{t("findings.tags_title")}</h2>
  {tag_section(ctx)}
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
