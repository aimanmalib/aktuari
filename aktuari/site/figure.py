"""A survival curve as a plate (wide and narrow SVG, a reading line) followed by its life table."""

from __future__ import annotations

import json

from aktuari import config
from aktuari.site import chart
from aktuari.site.context import DATA_ANCHOR, Context
from aktuari.site.fmt import integer, percent, percent_range


def labels(ctx: Context) -> dict[str, str]:
    t = ctx.t
    return {
        "title": t("home.chart_title"),
        "desc": t("home.chart_desc"),
        "axis_x": t("home.axis_x"),
        "at": t("home.chart_at", s="{s}", m="{m}"),
        "median": t("home.chart_median", m="{m}"),
    }


def plate(ctx: Context, curve: dict, chart_id: str, caption: str = "") -> str:
    t = ctx.t
    ticks = config.get(ctx.cfg, "site.chart_tick_months")
    names = labels(ctx)
    svgs = "".join(chart.render(curve, kind, ticks[kind], names, f"{chart_id}-{kind}") for kind in chart.SHAPES)
    wide = chart.SHAPES["wide"]
    t_max = chart.axis_max(curve["max_months"], ticks["wide"])
    reading = chart.thin(curve["points"], t_max, wide["width"] - wide["left"] - wide["right"])
    data = json.dumps({"points": reading, "readout": t.raw("home.readout")}, separators=(",", ":"))
    return f"""
<figure class="plate" data-curve="{chart_id}">
  <figcaption>{caption or t("home.chart_title")}</figcaption>
  <div class="plate-art">{svgs}</div>
  <p class="readout" aria-live="polite" data-hint="{t("home.readout_hint")}">{t("home.readout_hint")}</p>
  <script type="application/json" class="curve-data">{data.replace("</", "<\\/")}</script>
</figure>"""


def life_table(ctx: Context, curve: dict, caption_key: str = "home.table_caption") -> str:
    t = ctx.t
    link = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("home.table_link")}</a>'
    rows = "".join(
        f'<tr><th scope="row">{row["months"]}</th><td>{integer(row["at_risk"])}</td>'
        f"<td>{percent(row['survival'])}</td><td>{percent_range(row['lower'], row['upper'])}</td></tr>"
        for row in curve["table"]
    )
    return f"""
<table class="life">
  <caption>{t(caption_key, link=link)}</caption>
  <thead><tr><th scope="col">{t("home.col_months")}</th><th scope="col">{t("home.col_at_risk")}</th>
  <th scope="col">{t("home.col_survival")}</th><th scope="col">{t("home.col_ci")}</th></tr></thead>
  <tbody>{rows}</tbody>
</table>
"""


def figure(
    ctx: Context, curve: dict, chart_id: str, caption: str = "", table_caption: str = "home.table_caption"
) -> str:
    return plate(ctx, curve, chart_id, caption) + life_table(ctx, curve, table_caption)
