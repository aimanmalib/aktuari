"""The life table page `/jadual-hayat/` and the ranking line of every asset page (ADR 0031).

Everything here reads the life-table document (`aktuari.lifetable`), loaded only when `life_table.enabled` is true:
the headline (per 1,000 still ranked at `life_table.headline_months`), the chart, the table per entry year, exits by
age, chains compared within an entry year, and how many assets of each status today were ever ranked.
"""

from __future__ import annotations

from aktuari import config, lifetable_backtest, rank_history
from aktuari.site import lifechart, pages_rankbands
from aktuari.site.context import RANKINGS_ANCHOR, Context
from aktuari.site.fmt import esc, integer


class Life:
    """The life-table document with each asset's spell by id."""

    def __init__(self, document: dict, cfg: dict):
        self.doc = document
        self.cfg = cfg
        self.fields = document["fields"]
        self.by_id = {row[0]: dict(zip(self.fields, row, strict=True)) for row in document["assets"]}
        self.years = {y["year"]: y for y in document["years"] if y.get("curve")}
        self.last = len(document["dates"]) - 1
        self.ranks = rank_history.History(document, cfg)  # monthly ranks and exit chances (ADR 0034)

    def spell(self, asset_id: int) -> dict | None:
        """{first, last (YYYY-MM), months, state: now | recent | gone, year, before (in the first snapshot), shown}.

        `months` counts the rankings from first to end month, both included (the life-table duration); `shown`, the
        number printed, is for an asset ranked now the calendar months since its first ranking (2019-08 to 2026-12
        is 88) and the age its cohort curve is read at; otherwise `months`."""
        row = self.by_id.get(int(asset_id))
        if row is None:
            return None
        dates = self.doc["dates"]
        gone = row["last"] <= self.last - config.get(self.cfg, "life_table.exit_after_missing")
        state = "gone" if gone else ("now" if row["last"] == self.last else "recent")
        end = row["last"] if gone else self.last
        months = end - row["first"] + 1
        return {
            "first": dates[row["first"]],
            "last": dates[row["last"]],
            "months": months,
            "shown": months - 1 if state == "now" else months,
            "state": state,
            "year": dates[row["first"]][:4],
            "before": row["first"] == 0,
        }

    def cohort_at(self, year: str, months: int) -> int | None:
        return lifechart._value(self.years[year]["curve"], months) if year in self.years else None

    def headline(self) -> int | None:
        return lifechart._value(self.doc["all"]["curve"], config.get(self.cfg, "life_table.headline_months"))


def years_text(ctx: Context, months: int) -> str:
    return ctx.t("life.one_year") if months == 12 else ctx.t("life.n_years", n=f"{months / 12:g}")


def headline(ctx: Context, linked: bool = True) -> str:
    """'Of every 1,000 assets that entered … N were still ranked two years later.'"""
    num = (lambda text: _num(ctx, text)) if linked else esc
    months = config.get(ctx.cfg, "life_table.headline_months")
    return ctx.t(
        "life.headline",
        per=num(integer(config.get(ctx.cfg, "life_table.per"))),
        n=num(integer(ctx.life.headline())),
        years=years_text(ctx, months),
    )


def _num(ctx: Context, text: str) -> str:
    """A life-table number, linked to the ranking calls it was read from."""
    return ctx.num(text, RANKINGS_ANCHOR)


def _source(ctx: Context) -> str:
    return f'<a href="{ctx.href("receipts", anchor=RANKINGS_ANCHOR)}">{ctx.t("life.source_link")}</a>'


def figure(ctx: Context, chart_id: str) -> str:
    t, doc = ctx.t, ctx.life.doc
    months = config.get(ctx.cfg, "life_table.headline_months")
    words = {
        "title": t("life.chart_title"),
        "desc": t("life.chart_desc", n=integer(doc["counts"]["on_curve"]), min=integer(doc["rules"]["min_cohort"])),
        "axis_x": t("life.axis_x"),
        "axis_y": t("life.axis_y", per=integer(config.get(ctx.cfg, "life_table.per"))),
        "all": t("life.line_all", per="{per}", months="{months}"),
        "year": t("life.line_year", year="{year}", n="{n}", per="{per}", months="{months}"),
        "marker": t("life.marker", per="{per}", years=years_text(ctx, months)),
        "years": t("life.tick_years", n="{n}"),
    }
    rule = config.get(ctx.cfg, "life_table.home_points")
    marked = tuple(y for y in (rule["recent"], rule["early"]) if y in ctx.life.years)
    svgs = "".join(
        lifechart.render(doc, kind, words, f"{chart_id}-{kind}", months, marked) for kind in lifechart.SHAPES
    )
    keys = [("all", t("life.legend_all")), ("year", t("life.legend_year"))]
    if len(marked) == 2:
        keys.insert(1, ("mark", t("life.legend_mark", recent=esc(marked[0]), early=esc(marked[1]))))
    legend = "".join(f'<li><span class="swatch swatch-life-{k}" aria-hidden="true"></span>{w}</li>' for k, w in keys)
    return f"""
<figure class="plate life-plate">
  <figcaption>{words["title"]}</figcaption>
  <ul class="legend">{legend}</ul>
  <div class="plate-art">{svgs}</div>
</figure>"""


def _cell(row: dict | None) -> str:
    if row is None:
        return '<td class="muted">-</td>'
    return f"<td>{integer(row['per'])} <small>{integer(row['lo'])}–{integer(row['hi'])}</small></td>"


def _median(cohort: dict) -> str:
    m = cohort.get("median")
    if not m:
        return '<td class="muted">-</td>'
    interval = f" <small>{m['lo']}–{m['hi']}</small>" if m["lo"] is not None and m["hi"] is not None else ""
    return f"<td>{m['months']}{interval}</td>"


def table(ctx: Context) -> str:
    t, doc = ctx.t, ctx.life.doc
    horizons = config.get(ctx.cfg, "life_table.horizons_months")
    head = "".join(f'<th scope="col">{years_text(ctx, h)}</th>' for h in horizons)
    rows = [(t("life.row_all"), doc["all"], True)] + [(esc(y["year"]), y, False) for y in doc["years"]]
    body = []
    for label, cohort, whole in rows:
        cls = ' class="is-here"' if whole else ""
        if "horizons" not in cohort:
            few = t("life.too_few", n=integer(doc["rules"]["min_cohort"]))
            body.append(
                f'<tr><th scope="row">{label}</th><td>{integer(cohort["n"])}</td>'
                f'<td class="muted" colspan="{len(horizons) + 1}">{few}</td></tr>'
            )
            continue
        by = {h["months"]: h for h in cohort["horizons"]}
        cells = "".join(_cell(by.get(h)) for h in horizons)
        body.append(
            f'<tr{cls}><th scope="row">{label}</th><td>{integer(cohort["n"])}</td>{cells}{_median(cohort)}</tr>'
        )
    return f"""<div class="scroll" tabindex="0" role="region" aria-labelledby="l-table">
  <table class="groups life-table" aria-describedby="l-table-note">
  <thead><tr><th scope="col">{t("life.col_entered")}</th><th scope="col">{t("life.col_n")}</th>{head}
  <th scope="col">{t("life.col_median")}</th></tr></thead>
  <tbody>{"".join(body)}</tbody></table></div>
  <p class="caption" id="l-table-note">{
        t(
            "life.table_caption",
            per=integer(config.get(ctx.cfg, "life_table.per")),
            at_risk=integer(doc["rules"]["min_at_risk"]),
            link=_source(ctx),
        )
    }</p>"""


def hazard(ctx: Context) -> str:
    t = ctx.t
    rows = "".join(
        f'<tr><th scope="row">{r["age_year"]}</th><td>{integer(r["at_risk"])}</td><td>{integer(r["exited"])}</td>'
        f"<td>{r['rate'] * 100:.1f}%</td></tr>"
        for r in ctx.life.doc["hazard"]
    )
    return f"""<div class="scroll" tabindex="0" role="region" aria-labelledby="l-hazard">
  <table class="groups"><thead><tr><th scope="col">{t("life.col_age")}</th><th scope="col">{t("life.col_at_risk")}</th>
  <th scope="col">{t("life.col_left")}</th><th scope="col">{t("life.col_rate")}</th></tr></thead>
  <tbody>{rows}</tbody></table></div>"""


def chain_label(ctx: Context, key: str) -> str:
    entry = next((g for g in ctx.model["groups"]["chain"]["groups"] if g["key"] == key), {"key": key})
    return ctx.group_label("chain", entry)


def _per(s: float, ctx: Context) -> str:
    return integer(round(s * config.get(ctx.cfg, "life_table.per")))


def _p(p: float | None) -> str:
    if p is None:
        return "-"
    return "&lt; 0.0001" if p < 0.0001 else f"{p:.4f}"


def finding_text(ctx: Context, pair: dict) -> str:
    high, low = sorted((pair["a"], pair["b"]), key=lambda side: -side["s"])
    return ctx.t(
        "life.chain_finding",
        year=esc(pair["year"]),
        high=chain_label(ctx, high["group"]),
        high_per=_num(ctx, _per(high["s"], ctx)),
        low=chain_label(ctx, low["group"]),
        low_per=_num(ctx, _per(low["s"], ctx)),
        years=years_text(ctx, pair["months"]),
        p=_p(pair["p"]),
    )


def chains(ctx: Context) -> str:
    t, section = ctx.t, ctx.life.doc["chains"]
    rule = config.get(ctx.cfg, "life_table.compare")
    findings = "".join(f"<li>{finding_text(ctx, pair)}</li>" for pair in section["findings"])
    findings = f'<ol class="life-findings">{findings}</ol>' if findings else f"<p>{t('life.chain_none')}</p>"

    def side(s: dict) -> str:
        return f"<td>{chain_label(ctx, s['group'])} <small>{integer(s['n'])}</small></td><td>{_per(s['s'], ctx)}</td>"

    body = "".join(
        f'<tr><th scope="row">{esc(p["year"])}</th>{side(p["a"])}{side(p["b"])}'
        f"<td>{_p(p['p'])}</td><td>{t('life.pass_yes') if p['finding'] else t('life.pass_no')}</td></tr>"
        for p in section["tested"]
    )
    at = t("life.col_per_at", years=years_text(ctx, rule["months"]))
    rules = t(
        "life.chain_rules",
        n=integer(rule["min_n"]),
        years=years_text(ctx, rule["months"]),
        points=f"{rule['min_gap_points']:g}",
        p=f"{rule['p_max']:g}",
    )
    return f"""{findings}
<p class="caption">{rules}</p>
<div class="scroll" tabindex="0" role="region" aria-labelledby="l-chains">
  <table class="groups"><thead><tr><th scope="col">{t("life.col_entered")}</th>
  <th scope="col">{t("life.col_group")}</th><th scope="col">{at}</th>
  <th scope="col">{t("life.col_group")}</th><th scope="col">{at}</th><th scope="col">{t("life.col_p")}</th>
  <th scope="col">{t("life.col_finding")}</th></tr></thead><tbody>{body}</tbody></table></div>"""


def home_points(ctx: Context) -> list[str]:
    """The two findings the home page states in plain words (config life_table.home_points): two entry years at
    one age, and how few of the once-ranked assets that are not active today a query for inactive finds."""
    rule, per = config.get(ctx.cfg, "life_table.home_points"), integer(config.get(ctx.cfg, "life_table.per"))
    a, b = ctx.life.cohort_at(rule["recent"], rule["months"]), ctx.life.cohort_at(rule["early"], rule["months"])
    lines = []
    if a is not None and b is not None and a != b:
        lines.append(
            ctx.t(
                "life.point_faster" if a < b else "life.point_slower",
                recent=esc(rule["recent"]),
                early=esc(rule["early"]),
                a=_num(ctx, integer(a)),
                b=_num(ctx, integer(b)),
                per=per,
                years=years_text(ctx, rule["months"]),
            )
        )
    inactive, untracked = (ctx.life.doc["status"].get(s) for s in ("inactive", "untracked"))
    if inactive and untracked:
        gone = inactive["ever"] + untracked["ever"]
        counts = {"gone": gone, "untracked": untracked["ever"], "inactive": inactive["ever"]}
        lines.append(ctx.t("life.point_inactive", **{k: _num(ctx, integer(v)) for k, v in counts.items()}))
    return lines


def status_line(ctx: Context, status: str) -> str:
    row = ctx.life.doc["status"].get(status)
    if not row:
        return ""
    return ctx.t(
        f"life.status_{status}",
        listed=_num(ctx, integer(row["listed"])),
        ever=_num(ctx, integer(row["ever"])),
        never=_num(ctx, integer(row["never"])),
    )


def page(ctx: Context) -> str:
    t, doc = ctx.t, ctx.life.doc
    counts, median = doc["counts"], doc["all"]["median"]
    lede = t(
        "life.lede",
        n=_num(ctx, integer(counts["on_curve"])),
        first=esc(doc["dates"][1]),
        last=esc(doc["dates"][-1]),
        exited=_num(ctx, integer(counts["exited"])),
        still=_num(ctx, integer(counts["still_ranked"])),
    )
    if median:
        lede += " " + t("life.lede_median", months=_num(ctx, str(median["months"])), lo=median["lo"], hi=median["hi"])
    rules = doc["rules"]
    note = t(
        "life.rules",
        missing=integer(rules["exit_after_missing"]),
        first=esc(doc["dates"][0]),
        before=integer(counts["first_snapshot"]),
        gap=integer(rules["gap_report_months"]),
        gaps=_num(ctx, integer(counts["gap_assets"])),
        link=f'<a href="{ctx.href("method", anchor="m-life")}">{t("life.method_link")}</a>',
    )
    statuses = "".join(f"<li>{status_line(ctx, s)}</li>" for s in ("untracked", "inactive", "active"))
    return f"""
<section class="opening" aria-labelledby="l-title">
  <h1 id="l-title">{headline(ctx)}</h1>
  <p class="lede">{lede}</p>
  <p class="aside">{note}</p>
</section>
{figure(ctx, "l-chart")}
<section aria-labelledby="l-table">
  <h2 id="l-table">{t("life.table_title")}</h2>
  {table(ctx)}
</section>
{pages_rankbands.survivorship(ctx)}<section aria-labelledby="l-status">
  <h2 id="l-status">{t("life.status_title")}</h2>
  <ul class="life-status">{statuses}</ul>
</section>
<section aria-labelledby="l-chains">
  <h2 id="l-chains">{t("life.chains_title")}</h2>
  {chains(ctx)}
</section>
<section aria-labelledby="l-hazard">
  <h2 id="l-hazard">{t("life.hazard_title")}</h2>
  <p>{t("life.hazard_text")}</p>
  {hazard(ctx)}
</section>{lifetable_backtest.section(ctx)}{pages_rankbands.section(ctx)}{pages_rankbands.drawdown(ctx)}
<p class="caption">{t("life.limits", date=esc(doc["dates"][-1]), link=_source(ctx))}</p>
"""


def asset_line(ctx: Context, asset_id: int) -> str:
    """The ranking history sentence of one asset page, and its entry year's share still ranked at that age."""
    t, spell = ctx.t, ctx.life.spell(asset_id)
    if spell is None:
        return t("life.asset_never", first=esc(ctx.life.doc["dates"][0]))
    first = t("life.or_earlier", month=esc(spell["first"])) if spell["before"] else esc(spell["first"])
    text = t(
        f"life.asset_{spell['state']}",
        first=first,
        last=esc(spell["last"]),
        months=_num(ctx, integer(spell["shown"])),
        missing=integer(config.get(ctx.cfg, "life_table.exit_after_missing")),
    )
    at = None if spell["before"] else ctx.life.cohort_at(spell["year"], spell["shown"])
    if at is not None:
        text += " " + t(
            "life.asset_cohort",
            per=integer(config.get(ctx.cfg, "life_table.per")),
            year=esc(spell["year"]),
            n=_num(ctx, integer(at)),
            months=integer(spell["shown"]),
        )
    return text


def asset_section(ctx: Context, asset_id: int | str) -> str:
    """The section on static asset pages; the client page gets the same parts from its script."""
    if ctx.life is None:
        return ""
    link = f'<a href="{ctx.href("lifetable")}">{ctx.t("life.asset_link")}</a>'
    line = asset_line(ctx, int(asset_id)) if str(asset_id) else ""
    return f"""
<section aria-labelledby="a-life">
  <h2 id="a-life">{ctx.t("life.asset_title")}</h2>
  <p class="life-asset" data-isi="life">{line}</p>
  <p class="caption">{link}</p>
</section>"""


def client_data(ctx: Context) -> dict | None:
    """What the client-rendered asset page needs to write the same line: the life index, each entry year's share
    still ranked by month, and the raw sentences."""
    if ctx.life is None:
        return None
    keys = ("asset_now", "asset_recent", "asset_gone", "asset_never", "asset_cohort", "or_earlier")
    return {
        "index": f"/{config.get(ctx.cfg, 'search.index_dir')}/{config.get(ctx.cfg, 'life_table.index_dir')}/"
        f"{{bucket}}.json?v={ctx.index_version}",
        "per": config.get(ctx.cfg, "life_table.per"),
        "missing": config.get(ctx.cfg, "life_table.exit_after_missing"),
        "start": ctx.life.doc["dates"][0],
        "years": {year: [point[1] for point in c["curve"]] for year, c in ctx.life.years.items()},
        "text": {k: ctx.t.raw(f"life.{k}") for k in keys},
    }


def method_terms(ctx: Context) -> list[tuple[str, dict]]:
    """The life table's definitions on the method page, read from config (empty while the switch is off)."""
    if ctx.life is None:
        return []
    rules, doc = ctx.life.doc["rules"], ctx.life.doc
    return [
        ("ranked", {"endpoint": f"<code>{esc(doc['source']['endpoint'])}</code>", "first": esc(doc["dates"][0])}),
        ("exit", {"missing": integer(rules["exit_after_missing"])}),
        ("gap", {"gap": integer(rules["gap_report_months"]), "n": _num(ctx, integer(doc["counts"]["gap_assets"]))}),
        (
            "life_curve",
            {
                "first": esc(doc["dates"][0]),
                "before": _num(ctx, integer(doc["counts"]["first_snapshot"])),
                "min": integer(rules["min_cohort"]),
                "at_risk": integer(rules["min_at_risk"]),
            },
        ),
    ]
