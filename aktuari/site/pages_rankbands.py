"""Leaving the ranking within a year by rank band and age, on the site (ADR 0038, ADR 0039).

`aktuari.rank_hazard` computes the table from the life-table document's monthly ranks. This module shows it:
- the section `id="rank-bands"` of `/jadual-hayat/`: rank band x age band, each cell's rate and 95% interval, and the
  walk-forward test in one sentence;
- one sentence on the page of an asset ranked in the latest snapshot, from the cell of its rank and age today, inside
  the "Coins like this one" card (aktuari.site.likethis; no sentence when the cell has no number or the age is unknown);
- the same table, formatted, for the client asset page (`/aset/?id=`), which writes the same sentence.

The table is computed once per build and kept on the `Life` object.
"""

from __future__ import annotations

import re

from aktuari import config, lifetable_backtest, rank_hazard
from aktuari.site.context import RANKINGS_ANCHOR
from aktuari.site.fmt import esc, integer

ANCHOR = "rank-bands"


def found(ctx) -> dict | None:
    """The rank-band table of this build, or None without a life table or monthly ranks."""
    life = ctx.life
    if life is None:
        return None
    if not hasattr(life, "rank_bands"):
        life.rank_bands = rank_hazard.compute(life.doc, ctx.cfg)
    return life.rank_bands


def pct(value: float) -> str:
    """A rate in percent: one decimal below 10%, whole numbers above, so a small rate keeps its size."""
    percent = value * 100
    return f"{percent:.1f}" if round(percent, 1) < 10 else f"{percent:.0f}"


_RANK_END = re.compile(r"#[\d,]+")


def rank_words(ctx, table: dict, band: int, keep_whole: bool = False) -> str:
    """`#101–#500`; with `keep_whole` each end (`#` and its digits) sits in `<span class="nobr">` so a narrow
    table cell breaks only at the dash or a space (WebKit otherwise breaks after `#` or `,`)."""
    bounds = table["rank_bands"]
    low = f"{integer(bounds[band])}"
    if band + 1 < len(bounds):
        words = ctx.t("bands.rank_range", lo=low, hi=integer(bounds[band + 1] - 1))
    else:
        words = ctx.t("bands.rank_open", lo=low)
    return _RANK_END.sub(lambda m: f'<span class="nobr">{m.group(0)}</span>', words) if keep_whole else words


def age_words(ctx, table: dict, band: int) -> str:
    bounds = table["age_bands_months"]
    if band + 1 < len(bounds):
        return ctx.t("bands.age_range", lo=integer(bounds[band]), hi=integer(bounds[band + 1] - 1))
    return ctx.t("bands.age_open", lo=integer(bounds[band]))


def asset_line(ctx, rank: int, age_months: int) -> str:
    """The sentence for an asset ranked `rank` today and ranked for `age_months` months (today minus its first
    ranked month); empty when its cell has no number."""
    table = found(ctx)
    cell = rank_hazard.lookup(table, rank, age_months) if table else None
    if cell is None:
        return ""
    link = f'<a href="{ctx.href("lifetable", anchor=ANCHOR)}">{ctx.t("bands.asset_link")}</a>'
    return ctx.t(
        "bands.asset",
        ranks=rank_words(ctx, table, cell["band"]),
        ages=age_words(ctx, table, cell["age"]),
        n=integer(cell["assets"]),
        window=integer(table["window_months"]),
        q=ctx.num(pct(cell["rate"]) + "%", anchor=RANKINGS_ANCHOR),
        lo=pct(cell["lo"]),
        hi=pct(cell["hi"]) + "%",
        link=link,
    )


def _cells(table: dict) -> dict[tuple[int, int], list]:
    return {(row[0], row[1]): row for row in table["cells"]}


def section(ctx) -> str:
    """The section `id="rank-bands"` of `/jadual-hayat/`; empty without monthly ranks."""
    from aktuari.site import outcomes, top100_exits  # both import this module
    from aktuari.site.pages_lifetable import _num, _source

    table = found(ctx)
    if table is None:
        return ""
    t, by_key = ctx.t, _cells(table)
    ages = range(len(table["age_bands_months"]))
    head = f'<th scope="col">{t("bands.col_rank")}</th>' + "".join(
        f'<th scope="col">{age_words(ctx, table, a)}</th>' for a in ages
    )

    def cell(row: list | None) -> str:
        if row is None or row[5] is None:
            return f'<td><span class="muted">{t("bands.too_few")}</span></td>'
        return f"<td>{pct(row[5])}% <small>{pct(row[6])}–{pct(row[7])}</small></td>"

    rows = "".join(
        f'<tr><th scope="row">{rank_words(ctx, table, b, keep_whole=True)}</th>'
        + "".join(cell(by_key.get((b, a))) for a in ages)
        + "</tr>"
        for b in range(len(table["rank_bands"]))
    )
    window = integer(table["window_months"])
    test = table["backtest"]
    verdict = ""
    if test:
        years = [y["year"] for y in test["years"]]
        verdict = t(
            "bands.wf",
            first=esc(years[0]),
            last=esc(years[-1]),
            inside=_num(ctx, integer(test["inside"])),
            cells=_num(ctx, integer(test["cells"])),
            below=integer(test["below"]),
            above=integer(test["above"]),
        )
        if test["below"] > test["inside"] + test["above"]:
            verdict += " " + t("bands.wf_lower")
    least = integer(config.get(ctx.cfg, "rank_hazard.min_assets"))
    after = outcomes.section(ctx) + top100_exits.section(ctx, table)
    return f"""
<section aria-labelledby="{ANCHOR}">
  <h2 id="{ANCHOR}">{t("bands.title", window=window)}</h2>
  <p>{t("bands.text", window=window, missing=integer(config.get(ctx.cfg, "life_table.exit_after_missing")))}</p>
  <div class="scroll" tabindex="0" role="region" aria-labelledby="{ANCHOR}">
  <table class="groups rank-bands" aria-describedby="l-bands-note"><thead><tr>{head}</tr></thead>
  <tbody>{rows}</tbody></table></div>
  {f"<p>{verdict}</p>" if verdict else ""}
  <p class="caption" id="l-bands-note">{t("bands.caption", min=least, link=_source(ctx))}</p>{after}
</section>{lifetable_backtest.calibration(ctx)}"""


def client_data(ctx) -> dict | None:
    """What the client asset page needs to write the same sentence: bounds, formatted rates, texts."""
    table = found(ctx)
    if table is None:
        return None
    t = ctx.t
    return {
        "ranks": table["rank_bands"],
        "ages": table["age_bands_months"],
        "window": table["window_months"],
        "cells": {
            f"{r[0]},{r[1]}": [pct(r[5]), pct(r[6]), pct(r[7]), integer(r[4])]
            for r in table["cells"]
            if r[5] is not None
        },
        "href": ctx.href("lifetable", anchor=ANCHOR),
        "text": {
            k: t.raw(f"bands.{k}") for k in ("asset", "asset_link", "rank_range", "rank_open", "age_range", "age_open")
        },
    }


SURVIVORSHIP = "survivorship"


def survivorship_found(ctx) -> dict | None:
    """Survivorship bias, measured (`aktuari.survivorship`, ADR 0042), once per build; None without a life table or
    without a share for the assets active today."""
    life = ctx.life
    if life is None or ctx.assets is None:  # the status today comes from the catalogue
        return None
    if not hasattr(life, "survivorship"):
        from aktuari import survivorship

        statuses = {i: row["status"] for i, row in ctx.assets.by_id.items()}
        result = survivorship.compute(life.doc, statuses, ctx.cfg)
        life.survivorship = result if result and result["survivors"]["per"] is not None else None
    return life.survivorship


def _surv_bar(label: str, row: dict, per: int, this: bool) -> str:
    width = max(row["per"] / per * 100, 0.6)
    cls = ' class="this"' if this else ""
    return (
        f'<li{cls}><span class="like-label">{label}</span>'
        f'<span class="like-track" aria-hidden="true"><i style="width:{width:.1f}%"></i></span>'
        f'<span class="like-value">{integer(row["per"])}</span></li>'
    )


def survivorship(ctx) -> str:
    """The section `id="survivorship"` of `/jadual-hayat/`: the share still ranked at one age, counted over the assets
    active today and over every asset; empty without it."""
    from aktuari.site.pages_lifetable import _num, _source

    found_ = survivorship_found(ctx)
    if found_ is None:
        return ""
    t, s, a = ctx.t, found_["survivors"], found_["every"]
    per = config.get(ctx.cfg, "life_table.per")
    months = integer(found_["months"])
    bars = _surv_bar(t("surv.bar_survivors", n=integer(s["n"])), s, per, False) + _surv_bar(
        t("surv.bar_every", n=integer(a["n"])), a, per, True
    )
    line = t(
        "surv.line",
        s=_num(ctx, integer(s["per"])),
        lo=integer(s["lo"]),
        hi=integer(s["hi"]),
        a=_num(ctx, integer(a["per"])),
        alo=integer(a["lo"]),
        ahi=integer(a["hi"]),
        months=months,
    )
    exits = t("surv.exits", n=integer(s["n"]), e=integer(s["exited"]), all=integer(a["n"]), left=integer(a["exited"]))
    return f"""
<section aria-labelledby="{SURVIVORSHIP}">
  <h2 id="{SURVIVORSHIP}">{t("surv.title")}</h2>
  <p>{t("surv.text", first=esc(ctx.life.doc["dates"][0]))}</p>
  <p class="surv-line">{line}</p>
  <ul class="like-bars surv-bars" aria-label="{esc(t("surv.bars_label", months=months))}">{bars}</ul>
  <p>{exits}</p>
  <p class="caption">{t("surv.caption", link=_source(ctx))}</p>
</section>"""


def survivorship_link(ctx) -> str:
    """One sentence for the "Coins like this one" card that links to the section; empty without it."""
    if survivorship_found(ctx) is None:
        return ""
    link = f'<a href="{ctx.href("lifetable", anchor=SURVIVORSHIP)}">{ctx.t("surv.card_link")}</a>'
    return ctx.t("surv.card", first=esc(ctx.life.doc["dates"][0]), link=link)


DRAWDOWN = "drawdown"


def drawdown_found(ctx) -> dict | None:
    """The `drawdown` part of the life-table document (`aktuari.drawdown`, ADR 0045) with the rank-band table it
    shares bounds with, or None; the latest bands by id are kept on the `Life` object."""
    life = ctx.life
    part = life.doc.get("drawdown") if life is not None else None
    if not part or not part.get("every") or found(ctx) is None:
        return None
    if not hasattr(life, "drawdown_latest"):
        from aktuari import drawdown as model

        life.drawdown_latest = model.latest_bands(part)
    return part


def drawdown_words(ctx, part: dict, band: int) -> str:
    bounds = part["settings"]["drawdown.bands_percent"]
    if band == 0:
        return ctx.t("dd.band_first", hi=integer(bounds[1])) if len(bounds) > 1 else ctx.t("dd.band_any")
    if band + 1 < len(bounds):
        return ctx.t("dd.band_range", lo=integer(bounds[band]), hi=integer(bounds[band + 1] - 1))
    return ctx.t("dd.band_open", lo=integer(bounds[band]))


def _rate(row: list) -> str:
    return f"{pct(row[5])}% <small>{pct(row[6])}–{pct(row[7])}</small>"


def _apart(by_key: dict, bands: int, deep: int) -> dict[str, int]:
    """Per rank band with a number in both: is the deepest drawdown band's rate above, below or level with (the
    95% intervals overlap) the shallowest band's?"""
    out = {"higher": 0, "lower": 0, "same": 0}
    for b in range(bands):
        low, high = by_key.get((b, 0)), by_key.get((b, deep))
        if low is None or high is None or low[5] is None or high[5] is None:
            continue
        side = "higher" if high[6] > low[7] else ("lower" if high[7] < low[6] else "same")
        out[side] += 1
    return out


def drawdown(ctx) -> str:
    """The section `id="drawdown"` of `/jadual-hayat/`: the rank-band exit rate by how far the price stood below the
    asset's earlier monthly high; empty without the part."""
    from aktuari.site.pages_lifetable import _num, _source

    part = drawdown_found(ctx)
    if part is None:
        return ""
    t, table = ctx.t, found(ctx)
    by_key = {(r[0], r[1]): r for r in part["cells"]}
    every = {r[1]: r for r in part["every"]}
    deep = len(part["settings"]["drawdown.bands_percent"]) - 1
    dds = range(deep + 1)
    head = f'<th scope="col">{t("bands.col_rank")}</th>' + "".join(
        f'<th scope="col">{drawdown_words(ctx, part, d)}</th>' for d in dds
    )

    def cell(row: list | None) -> str:
        if row is None or row[5] is None:
            return f'<td><span class="muted">{t("bands.too_few")}</span></td>'
        return f"<td>{_rate(row)}</td>"

    rows = "".join(
        f'<tr><th scope="row">{rank_words(ctx, table, b, keep_whole=True)}</th>'
        + "".join(cell(by_key.get((b, d))) for d in dds)
        + "</tr>"
        for b in range(len(table["rank_bands"]))
    )
    rows += (
        f'<tr class="dd-every"><th scope="row">{t("dd.row_every")}</th>'
        + "".join(cell(every.get(d)) for d in dds)
        + "</tr>"
    )
    window = integer(table["window_months"])
    lines = []
    low, high = every.get(0), every.get(deep)
    if low and high and low[5] is not None and high[5] is not None:
        lines.append(t("dd.every", deep=drawdown_words(ctx, part, deep), shallow=drawdown_words(ctx, part, 0),
                       window=window, d=_num(ctx, pct(high[5]) + "%"), dlo=pct(high[6]), dhi=pct(high[7]) + "%",
                       s=_num(ctx, pct(low[5]) + "%"), slo=pct(low[6]), shi=pct(low[7]) + "%"))  # fmt: skip
        sides = _apart(by_key, len(table["rank_bands"]), deep)
        lines.append(t("dd.mixed", bands=integer(sum(sides.values())), **{k: integer(v) for k, v in sides.items()}))
    least = integer(part["settings"]["rank_hazard.min_assets"])
    prior = integer(part["settings"]["drawdown.min_prior_months"])
    return f"""
<section aria-labelledby="{DRAWDOWN}">
  <h2 id="{DRAWDOWN}">{t("dd.title", window=window)}</h2>
  <p>{t("dd.text", window=window, n=integer(part["observations"]))}</p>
  {"".join(f"<p>{line}</p>" for line in lines)}
  <div class="scroll" tabindex="0" role="region" aria-labelledby="{DRAWDOWN}">
  <table class="groups rank-bands dd-table" aria-describedby="l-dd-note"><thead><tr>{head}</tr></thead>
  <tbody>{rows}</tbody></table></div>
  <p class="caption" id="l-dd-note">{t("dd.caption", prior=prior, min=least, link=_source(ctx))}</p>
</section>"""


def drawdown_line(ctx, asset_id: int, rank: int) -> str:
    """One sentence for the "Coins like this one" card of an asset ranked `rank` in the latest snapshot: its drawdown
    band there and the exit rate of its cell; empty when either is missing."""
    from aktuari import drawdown as model

    part = drawdown_found(ctx)
    if part is None:
        return ""
    table = found(ctx)
    band = ctx.life.drawdown_latest.get(int(asset_id))
    cell = model.lookup(part, band, rank, table["rank_bands"])
    if cell is None:
        return ""
    link = f'<a href="{ctx.href("lifetable", anchor=DRAWDOWN)}">{ctx.t("dd.card_link")}</a>'
    return ctx.t(
        "dd.card",
        month=esc(ctx.life.doc["dates"][-1]),
        band=drawdown_words(ctx, part, band),
        ranks=rank_words(ctx, table, cell["rank_band"]),
        window=integer(table["window_months"]),
        q=ctx.num(pct(cell["rate"]) + "%", anchor=RANKINGS_ANCHOR),
        lo=pct(cell["lo"]),
        hi=pct(cell["hi"]) + "%",
        n=integer(cell["assets"]),
        link=link,
    )
