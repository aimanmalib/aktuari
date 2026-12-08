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
from aktuari.site import pages_rankbands
from aktuari.site.context import RANKINGS_ANCHOR, Context
from aktuari.site.fmt import esc, integer

SHAPE = {"width": 600, "left": 8, "right": 8, "top": 30, "plot": 230, "bottom": 40, "year_step": 2, "edge": 40}
"""One shape for every screen: the viewBox scales, and life.css sets the text size (in viewBox units) per screen
width so labels stay readable on a phone. `edge` is how close to either end of the plot the highest-rank number
switches from centred to start/end anchored; labels are placed in em so they follow the text size."""


class Frame:
    """Geometry of the chart: month index -> x, rank -> y (log scale, #1 at the top), whole viewBox units."""

    def __init__(self, months: int, max_rank: int):
        s = SHAPE
        self.s, self.months, self.max_rank = s, months, max_rank
        self.x0, self.x1 = s["left"], s["width"] - s["right"]
        self.top, self.bottom = s["top"], s["top"] + s["plot"]
        self.height = self.bottom + s["bottom"]

    def x(self, index: int) -> int:
        return round(self.x0 + (self.x1 - self.x0) * index / max(1, self.months - 1))

    def y(self, rank: int) -> int:
        share = math.log10(min(max(rank, 1), self.max_rank)) / math.log10(self.max_rank)
        return round(self.top + (self.bottom - self.top) * share)


def line_path(frame: Frame, first: int, series: list[int]) -> str:
    """One subpath per run of ranked months, in relative steps (`l dx dy`, `h dx`) between whole-unit points; a run
    of one month is a short tick so it stays visible."""
    parts, run = [], []
    for offset, rank in enumerate([*series, 0]):
        if rank:
            run.append((frame.x(first + offset), frame.y(rank)))
            continue
        if len(run) == 1:
            (x, y) = run[0]
            parts.append(f"M{x - 2} {y}h4")
        elif run:
            steps = [f"M{run[0][0]} {run[0][1]}"]
            for (ax, ay), (bx, by) in zip(run, run[1:], strict=False):
                steps.append(f"h{bx - ax}" if by == ay else f"l{bx - ax} {by - ay}")
            parts.append("".join(steps))
        run = []
    return "".join(parts)


def _words(ctx: Context) -> dict:
    t, first = ctx.t, ctx.life.doc["dates"][0]
    return {"title": t("rank.chart_title"), "desc": t("rank.chart_desc", start=esc(first)), "axis": t("rank.axis")}


def _frame(ctx: Context) -> Frame:
    return Frame(len(ctx.life.doc["dates"]), config.get(ctx.cfg, "rank_chart.max_rank"))


def frame_svg(ctx: Context, inner: str = "") -> str:
    """The frame: rank gridlines (log) with their numbers just above them, year ticks, axis note; `inner` goes in
    the data group. Text offsets are in em, so they follow the text size life.css sets for the screen."""
    dates = ctx.life.doc["dates"]
    frame = _frame(ctx)
    s, words = frame.s, _words(ctx)
    parts = [
        f'<svg class="rank" viewBox="0 0 {s["width"]} {frame.height}" role="img" aria-labelledby="rank-t rank-d" '
        f'data-x0="{frame.x0}" data-x1="{frame.x1}" data-top="{frame.top}" data-bottom="{frame.bottom}" '
        f'data-months="{frame.months}" data-max="{frame.max_rank}" data-edge="{s["edge"]}">',
        f'<title id="rank-t">{words["title"]}</title><desc id="rank-d">{words["desc"]}</desc>',
    ]
    for rank in config.get(ctx.cfg, "rank_chart.rank_ticks"):
        y = frame.y(rank)
        parts.append(f'<path class="life-grid" d="M{frame.x0} {y}H{frame.x1}"/>')
        parts.append(f'<text class="life-tick" x="{frame.x0}" y="{y}" dy="-.35em">#{integer(rank)}</text>')
    years = sorted({d[:4] for d in dates if d.endswith("-01")})
    for year in years[:: s["year_step"]]:
        x = frame.x(dates.index(f"{year}-01"))
        parts.append(f'<path class="life-axis" d="M{x} {frame.bottom}v5"/>')
        parts.append(
            f'<text class="life-tick" x="{x}" y="{frame.bottom + 6}" dy="1em" text-anchor="middle">{year}</text>'
        )
    parts.append(f'<path class="life-axis" d="M{frame.x0} {frame.bottom}H{frame.x1}"/>')
    parts.append(f'<text class="life-note rank-note" x="{frame.x1}" y="{frame.top}" dy="-.35em" text-anchor="end">')
    parts.append(f'{words["axis"]}</text><g class="rank-data">{inner}</g></svg>')
    return "".join(parts)


def label_at(frame: Frame, px: int, py: int) -> tuple[int, int, str]:
    """Where the highest-rank number goes, as x, y and the rest of its attributes. Above its dot; a dot on the top
    line (#1) has no room above, so its number sits in the top margin to the right, past the gridline's own "#1".
    Near either end of the plot the number is anchored at the start or the end. The client script does the same."""
    edge = frame.s["edge"]
    if py - 10 < frame.top:
        shift = ' dx="2em"' if px < frame.x0 + edge else ""
        return px + 8, frame.top, f'dy="-.35em"{shift} text-anchor="start"'
    if px < frame.x0 + edge:
        return px - 4, py - 8, 'text-anchor="start"'
    if px > frame.x1 - edge:
        return px + 4, py - 8, 'text-anchor="end"'
    return px, py - 8, 'text-anchor="middle"'


def marks(ctx: Context, first: int, series: list[int]) -> str:
    """The line, the dot and number at the highest rank, the dot at the last ranked month."""
    frame = _frame(ctx)
    peak = min(r for r in series if r)
    at = first + series.index(peak)
    px, py = frame.x(at), frame.y(peak)
    lx, ly = frame.x(first + len(series) - 1), frame.y(series[-1])
    label_x, label_y, rest = label_at(frame, px, py)
    return (
        f'<path class="rank-line" d="{line_path(frame, first, series)}"/>'
        f'<circle class="rank-end" cx="{lx}" cy="{ly}" r="3.5"/>'
        f'<circle class="life-dot" cx="{px}" cy="{py}" r="4.5"/>'
        f'<text class="life-label" x="{label_x}" y="{label_y}" {rest}>#{integer(peak)}</text>'
    )


def _rank(ctx: Context, value: int) -> str:
    return ctx.num(f"#{integer(value)}", anchor=RANKINGS_ANCHOR)


def facts_text(ctx: Context, facts: dict) -> str:
    t = ctx.t
    text = t("rank.peak", rank=_rank(ctx, facts["peak"]), month=esc(facts["peak_month"]))
    key = "rank.now" if facts["ranked_now"] else "rank.last"
    return text + " " + t(key, rank=_rank(ctx, facts["last_rank"]), month=esc(facts["last_month"]))


def chance_words(ctx: Context, age: int) -> str:
    """The chance an asset ranked `age` months leaves within the window, or why it is not given. `age` counts the
    monthly rankings with both ends included (the key of `exit_chances`); the sentence prints the months since the
    first ranking, age - 1, the same number as the life line."""
    window = config.get(ctx.cfg, "rank_chart.exit_window_months")
    row = ctx.life.ranks.chances.get(age)
    if row is None:
        return ctx.t("rank.exit_few", months=integer(age - 1), window=integer(window))
    q, lo, hi, _ = row
    return ctx.t(
        "rank.exit",
        months=integer(age - 1),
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
    known_now = spell and spell["state"] == "now" and not spell["before"]
    exit_line = chance_words(ctx, spell["months"]) if known_now else ""
    band_line = pages_rankbands.asset_line(ctx, facts["last_rank"], spell["months"] - 1) if known_now else ""
    chart = frame_svg(ctx, marks(ctx, first, series) if found else "")
    hidden = "" if found else " hidden"
    source = f'<a href="{ctx.href("receipts", anchor=RANKINGS_ANCHOR)}">{t("rank.source")}</a>'
    return f"""
<section class="rank-history" aria-labelledby="a-rank"{hidden}>
  <h2 id="a-rank">{t("rank.title")}</h2>
  <p class="rank-facts" data-isi="rank-facts">{facts_text(ctx, facts) if facts else ""}</p>
  <figure class="rank-figure">{chart}</figure>
  <p class="rank-exit" data-isi="rank-exit">{exit_line}</p>
  <p class="rank-band" data-isi="rank-band">{band_line}</p>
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
