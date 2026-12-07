"""An asset's monthly rank as inline SVG, and the sentences under it (ADR 0034). Colours come from CSS tokens.

Every asset is drawn on the same frame: one shared timeline from the first to the last monthly snapshot, the rank on
a log scale with #1 at the top. So a coin that was ranked for 19 months in 2017-2018 shows a short line far to the
left and nothing after it, and a coin still ranked shows where it is today. Months the asset is missing from a
snapshot are gaps in the line. The highest rank carries a dot and its number; the last ranked month carries a dot.

Static asset pages get the line drawn here. The client page (`/aset/?id=`) gets the same empty frame, whose <svg>
carries its geometry as data attributes, and its script draws the line with the same arithmetic from the life index.
"""

from __future__ import annotations

import math

from aktuari import config
from aktuari.site.context import RANKINGS_ANCHOR, Context
from aktuari.site.fmt import esc, integer

SHAPES = {
    "wide": {"width": 720, "left": 68, "right": 18, "top": 18, "plot": 210, "bottom": 34, "font": 13, "year_step": 2},
    "narrow": {"width": 360, "left": 58, "right": 12, "top": 16, "plot": 170, "bottom": 32, "font": 12, "year_step": 4},
}


class Frame:
    """Geometry of one chart shape: month index -> x, rank -> y (log scale, #1 at the top)."""

    def __init__(self, kind: str, months: int, max_rank: int):
        s = SHAPES[kind]
        self.kind, self.s, self.months, self.max_rank = kind, s, months, max_rank
        self.x0, self.x1 = s["left"], s["width"] - s["right"]
        self.top, self.bottom = s["top"], s["top"] + s["plot"]
        self.height = self.bottom + s["bottom"]

    def x(self, index: int) -> float:
        return round(self.x0 + (self.x1 - self.x0) * index / max(1, self.months - 1), 1)

    def y(self, rank: int) -> float:
        share = math.log10(min(max(rank, 1), self.max_rank)) / math.log10(self.max_rank)
        return round(self.top + (self.bottom - self.top) * share, 1)


def line_path(frame: Frame, first: int, series: list[int]) -> str:
    """One subpath per run of ranked months; a run of one month is a short tick so it stays visible."""
    parts, run = [], []
    for offset, rank in enumerate([*series, 0]):
        if rank:
            run.append((frame.x(first + offset), frame.y(rank)))
            continue
        if len(run) == 1:
            (x, y) = run[0]
            parts.append(f"M{x - 1.5:g} {y:g}H{x + 1.5:g}")
        elif run:
            parts.append(f"M{run[0][0]:g} {run[0][1]:g}" + "".join(f"L{x:g} {y:g}" for x, y in run[1:]))
        run = []
    return "".join(parts)


def _words(ctx: Context) -> dict:
    t = ctx.t
    return {"title": t("rank.chart_title"), "desc": t("rank.chart_desc"), "axis": t("rank.axis")}


def frame_svg(ctx: Context, kind: str, chart_id: str, inner: str = "") -> str:
    """The shared frame: rank gridlines (log), year ticks, axis note; `inner` goes in the data group."""
    dates = ctx.life.doc["dates"]
    frame = Frame(kind, len(dates), config.get(ctx.cfg, "rank_chart.max_rank"))
    s, words, font = frame.s, _words(ctx), frame.s["font"]
    parts = [
        f'<svg class="rank rank-{kind}" viewBox="0 0 {s["width"]} {frame.height:g}" role="img" '
        f'aria-labelledby="{chart_id}-t {chart_id}-d" style="font-size:{font}px" data-x0="{frame.x0:g}" '
        f'data-x1="{frame.x1:g}" data-top="{frame.top:g}" data-bottom="{frame.bottom:g}" '
        f'data-months="{frame.months}" data-max="{frame.max_rank}">',
        f'<title id="{chart_id}-t">{words["title"]}</title><desc id="{chart_id}-d">{words["desc"]}</desc>',
    ]
    for rank in config.get(ctx.cfg, "rank_chart.rank_ticks"):
        y = frame.y(rank)
        parts.append(f'<line class="life-grid" x1="{frame.x0:g}" x2="{frame.x1:g}" y1="{y:g}" y2="{y:g}"/>')
        parts.append(
            f'<text class="life-tick" x="{frame.x0 - 6:g}" y="{y + font * 0.35:g}" text-anchor="end">'
            f"#{integer(rank)}</text>"
        )
    years = sorted({d[:4] for d in dates if d.endswith("-01")})
    for year in years[:: s["year_step"]]:
        x = frame.x(dates.index(f"{year}-01"))
        parts.append(f'<line class="life-axis" x1="{x:g}" x2="{x:g}" y1="{frame.bottom:g}" y2="{frame.bottom + 5:g}"/>')
        parts.append(
            f'<text class="life-tick" x="{x:g}" y="{frame.bottom + 6 + font:g}" text-anchor="middle">{year}</text>'
        )
    parts.append(
        f'<line class="life-axis" x1="{frame.x0:g}" x2="{frame.x1:g}" y1="{frame.bottom:g}" y2="{frame.bottom:g}"/>'
    )
    parts.append(f'<text class="life-note rank-note" x="{frame.x1:g}" y="{frame.top - 5:g}" text-anchor="end">')
    parts.append(f'{words["axis"]}</text><g class="rank-data">{inner}</g></svg>')
    return "".join(parts)


def label_at(frame: Frame, px: float, py: float) -> tuple[float, float, str]:
    """Where the highest-rank number goes: above its dot, or under it when the dot is at the top; never past the
    plot's ends (the client script places it the same way)."""
    font = frame.s["font"]
    y = py - 10 if py - 10 - font >= frame.top - font else py + font + 8
    if px < frame.x0 + 2 * font:
        return px - 4, y, "start"
    if px > frame.x1 - 2 * font:
        return px + 4, y, "end"
    return px, y, "middle"


def marks(ctx: Context, kind: str, first: int, series: list[int]) -> str:
    """The line, the dot and number at the highest rank, the dot at the last ranked month."""
    dates = ctx.life.doc["dates"]
    frame = Frame(kind, len(dates), config.get(ctx.cfg, "rank_chart.max_rank"))
    peak = min(r for r in series if r)
    at = first + series.index(peak)
    px, py = frame.x(at), frame.y(peak)
    lx, ly = frame.x(first + len(series) - 1), frame.y(series[-1])
    label_x, label_y, anchor = label_at(frame, px, py)
    return (
        f'<path class="rank-line" d="{line_path(frame, first, series)}"/>'
        f'<circle class="rank-end" cx="{lx:g}" cy="{ly:g}" r="3.5"/>'
        f'<circle class="life-dot" cx="{px:g}" cy="{py:g}" r="4.5"/>'
        f'<text class="life-label" x="{label_x:g}" y="{label_y:g}" text-anchor="{anchor}">#{integer(peak)}</text>'
    )


def _rank(ctx: Context, value: int) -> str:
    return ctx.num(f"#{integer(value)}", anchor=RANKINGS_ANCHOR)


def facts_text(ctx: Context, facts: dict) -> str:
    t = ctx.t
    text = t("rank.peak", rank=_rank(ctx, facts["peak"]), month=esc(facts["peak_month"]))
    key = "rank.now" if facts["ranked_now"] else "rank.last"
    return text + " " + t(key, rank=_rank(ctx, facts["last_rank"]), month=esc(facts["last_month"]))


def chance_words(ctx: Context, age: int) -> str:
    """The chance an asset ranked `age` months leaves within the window, or why it is not given."""
    window = config.get(ctx.cfg, "rank_chart.exit_window_months")
    row = ctx.life.ranks.chances.get(age)
    if row is None:
        return ctx.t("rank.exit_few", months=integer(age), window=integer(window))
    q, lo, hi, _ = row
    return ctx.t(
        "rank.exit",
        months=integer(age),
        window=integer(window),
        q=ctx.num(f"{q * 100:.0f}%", anchor=RANKINGS_ANCHOR),
        lo=f"{lo * 100:.0f}",
        hi=f"{hi * 100:.0f}%",
    )


def section(ctx: Context, asset_id: int | str) -> str:
    """The rank section of an asset page; empty for an asset never ranked (the life line says so). With no id, the
    empty, hidden section the client page fills."""
    if ctx.life is None or not ctx.life.ranks.by_id:
        return ""
    t = ctx.t
    found = ctx.life.ranks.series(int(asset_id)) if str(asset_id) else None
    if str(asset_id) and found is None:
        return ""
    first, series = found if found else (0, [])
    facts = ctx.life.ranks.facts(int(asset_id)) if found else None
    spell = ctx.life.spell(int(asset_id)) if found else None
    exit_line = chance_words(ctx, spell["months"]) if spell and spell["state"] == "now" and not spell["before"] else ""
    charts = "".join(
        frame_svg(ctx, kind, f"rank-{kind}", marks(ctx, kind, first, series) if found else "") for kind in SHAPES
    )
    hidden = "" if found else " hidden"
    source = f'<a href="{ctx.href("receipts", anchor=RANKINGS_ANCHOR)}">{t("rank.source")}</a>'
    return f"""
<section class="rank-history" aria-labelledby="a-rank"{hidden}>
  <h2 id="a-rank">{t("rank.title")}</h2>
  <p class="rank-facts" data-isi="rank-facts">{facts_text(ctx, facts) if facts else ""}</p>
  <figure class="rank-figure">{charts}</figure>
  <p class="rank-exit" data-isi="rank-exit">{exit_line}</p>
  <p class="caption">{t("rank.caption", link=source)}</p>
</section>"""


def client_data(ctx: Context) -> dict | None:
    """What the client page needs to write the same section: dates, sentences, exit chances by age (formatted)."""
    if ctx.life is None or not ctx.life.ranks.by_id:
        return None
    chances = ctx.life.ranks.chances
    return {
        "dates": ctx.life.doc["dates"],
        "window": config.get(ctx.cfg, "rank_chart.exit_window_months"),
        "chances": {str(a): [f"{v * 100:.0f}" for v in row[:3]] for a, row in chances.items()},
        "receipts": ctx.href("receipts", anchor=RANKINGS_ANCHOR),
        "text": {k: ctx.t.raw(f"rank.{k}") for k in ("peak", "now", "last", "exit", "exit_few")},
    }
