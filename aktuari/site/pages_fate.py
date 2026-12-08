"""The top-100 fate table (PRD K8) and the API feedback page (PRD S6)."""

from __future__ import annotations

from aktuari import config
from aktuari.site import bars
from aktuari.site.context import DATA_ANCHOR, DOWNLOADS, FATE_ANCHOR, Context
from aktuari.site.fmt import integer, markdown, percent

FEEDBACK_FILE = "FEEDBACK.md"


def fate(ctx: Context) -> str:
    t, table = ctx.t, ctx.model["fate"]
    opening = f"""
<section class="opening" aria-labelledby="n-title">
  <h1 id="n-title">{t("fate.title")}</h1>
  <p class="lede">{t("fate.lede")}</p>
</section>"""
    if table is None:
        return opening + f"<p>{t('fate.pending')}</p>"
    rows = table["rows"]
    top = table["top"]
    title, desc = t("fate.chart_title", top=top), t("fate.chart_desc", top=top)
    svgs = "".join(bars.render(rows, kind, title, desc, f"fate-{kind}", inner="still_top") for kind in bars.SHAPES)
    legend = "".join(
        f'<li><span class="swatch swatch-{name}" aria-hidden="true"></span>{t(f"fate.legend_{name}")}</li>'
        for name, _ in bars.SEGMENTS
    )
    still = t("fate.legend_still_top", top=top)
    legend += f'<li><span class="swatch swatch-still-top" aria-hidden="true"></span>{still}</li>'
    picked = ctx.model.get("fate_finding")
    body = "".join(_row(ctx, row, top, picked) for row in rows)
    latest = rows[-1]
    link = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("home.table_link")}</a>'
    headline = rows[0]
    if picked:
        headline = next(r for r in rows if r["date"] == picked["date"])
    summary = t(
        "fate.summary",
        date=headline["date"],
        n=ctx.num(integer(headline["n"])),
        inactive=ctx.num(percent(headline["inactive"] / (headline["n"] or 1))),
        still=ctx.num(percent(headline["still_top"] / (headline["n"] or 1))),
        top=top,
    )
    window = table.get("window_months")
    note = f'<p class="caption">{t("fate.window", months=window, first=rows[0]["date"])}</p>' if window else ""
    if picked:
        note += (
            f'<p class="caption">{t("fate.finding_note", n=integer(config.get(ctx.cfg, "findings.fate_min_n")))}</p>'
        )
    return f"""{opening}
<p>{summary}</p>{note}
<figure class="plate">
  <figcaption>{title}</figcaption>
  <ul class="legend">{legend}</ul>
  <div class="plate-art">{svgs}</div>
</figure>
<div class="scroll" tabindex="0" role="region" aria-labelledby="n-table"><table class="fate" aria-labelledby="n-table">
  <thead><tr><th scope="col">{t("fate.col_date")}</th><th scope="col">{t("fate.col_n")}</th>
  <th scope="col">{t("fate.col_active")}</th><th scope="col">{t("fate.col_inactive")}</th>
  <th scope="col">{t("fate.col_other")}</th><th scope="col">{t("fate.col_still_top", top=top)}</th></tr></thead>
  <tbody>{body}</tbody></table></div>
<p class="caption" id="n-table">{t("fate.table_caption", top=top, link=link, latest=latest["date"])}</p>
<p class="downloads">{t("fate.download", link=f'<a href="/{DOWNLOADS}fate.csv" download>fate.csv</a>')}</p>
"""


def _row(ctx: Context, row: dict, top: int, picked: dict | None = None) -> str:
    n = row["n"] or 1
    cells = [row["active"], row["inactive"], row["untracked"] + row["unknown"], row["still_top"]]
    tds = "".join(f"<td>{percent(c / n)}</td>" for c in cells)
    date = row["date"]
    if row.get("receipt"):
        date = f'<a href="{ctx.href("receipts", anchor="r-" + row["receipt"][:12])}">{date}</a>'
    here = f' id="{FATE_ANCHOR}" class="is-here"' if picked and picked["date"] == row["date"] else ""
    return f'<tr{here}><th scope="row">{date}</th><td>{integer(row["n"])}</td>{tds}</tr>'


def feedback(ctx: Context) -> str:
    t = ctx.t
    path = ctx.root / FEEDBACK_FILE
    if path.exists():
        text = path.read_text(encoding="utf-8")
        # The page has its own title; the file's first-level heading is dropped.
        lines = [line for line in text.splitlines() if not line.startswith("# ")]
        body = f'<section class="prose feedback" lang="en">{markdown(chr(10).join(lines))}</section>'
    else:
        body = f"<p>{t('feedback.pending')}</p>"
    return f"""
<section class="opening" aria-labelledby="k-title">
  <h1 id="k-title">{t("feedback.title")}</h1>
  <p class="lede">{t("feedback.lede")}</p>
</section>
{body}
"""
