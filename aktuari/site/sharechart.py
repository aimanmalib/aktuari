"""The inactive share as inline SVG, drawn at build time (ADR 0004, 0013). Colours come from CSS tokens.

Two charts:
- `timeline`: one column per calendar quarter, from the first quarter in the model to the last, so an empty quarter
  leaves a gap instead of closing it up. A dot and a 95% whisker where the group is large enough for a share; under
  the plot, a strip of grey columns with the number of assets added that quarter (paler where too few for a share).
- `ladder`: one row per tag or chain group, a dot and a whisker on a 0-100% scale, the count where too few.

Both draw the share of the whole catalogue as a dashed reference line, and can single out one group (the page it is
on). Each mark carries a <title> with its numbers; the table under every chart holds the same numbers for reading.
"""

from __future__ import annotations

from aktuari.site.fmt import integer, percent, percent_range

TIMELINE = {
    "wide": {"width": 720, "left": 44, "right": 16, "top": 16, "plot": 220, "gap": 50, "strip": 46, "bottom": 6},
    "narrow": {"width": 360, "left": 38, "right": 10, "top": 14, "plot": 200, "gap": 46, "strip": 40, "bottom": 6},
}
LADDER = {
    "wide": {"width": 720, "left": 176, "right": 20, "row": 30, "label": 0, "top": 8, "bottom": 52},
    "narrow": {"width": 360, "left": 10, "right": 16, "row": 44, "label": 16, "top": 8, "bottom": 52},
}
FONT = {"wide": 13, "narrow": 12}
SHARE_TICKS = (0.0, 0.25, 0.5, 0.75, 1.0)


def quarter_index(key: str) -> int:
    """'2014-q3' -> a running quarter number, so that gaps between quarters can be measured."""
    year, quarter = key.split("-q")
    return int(year) * 4 + int(quarter) - 1


def _mark_title(row: dict, words: dict[str, str]) -> str:
    if row["share"] is None:
        return words["too_few"].replace("{label}", row["label"]).replace("{n}", integer(row["n"]))
    return (
        words["mark"]
        .replace("{label}", row["label"])
        .replace("{share}", percent(row["share"]))
        .replace("{ci}", percent_range(row["lower"], row["upper"]))
        .replace("{n}", integer(row["n"]))
    )


def _state(row: dict, highlight: str | tuple[str, ...] | None) -> str:
    """One key, or several (a finding singles out both of its groups)."""
    if highlight is None:
        return ""
    keys = (highlight,) if isinstance(highlight, str) else highlight
    return " is-here" if row["key"] in keys else " is-muted"


def _open(kind: str, chart: str, width: int, height: float, words: dict[str, str], chart_id: str) -> list[str]:
    return [
        f'<svg class="share share-{chart} share-{kind}" viewBox="0 0 {width} {height:g}" role="img" '
        f'aria-labelledby="{chart_id}-t {chart_id}-d" style="font-size:{FONT[kind]}px">',
        f'<title id="{chart_id}-t">{words["title"]}</title><desc id="{chart_id}-d">{words["desc"]}</desc>',
    ]


def timeline(
    rows: list[dict],
    kind: str,
    words: dict[str, str],
    chart_id: str,
    overall: float | None,
    year_step: int,
    highlight: str | tuple[str, ...] | None = None,
) -> str:
    """`rows` are quarter groups in time order with `key`, `label` (escaped), `n`, `share`, `lower`, `upper`.
    `words` holds escaped text: title, desc, mark, too_few, overall (with {share}) and strip (axis title)."""
    s = TIMELINE[kind]
    font = FONT[kind]
    first, last = quarter_index(rows[0]["key"]), quarter_index(rows[-1]["key"])
    slots = last - first + 1
    x0, x1 = s["left"], s["width"] - s["right"]
    slot = (x1 - x0) / slots
    py0, py1 = s["top"] + s["plot"], s["top"]
    sy1 = py0 + s["gap"]
    sy0 = sy1 + s["strip"]
    height = sy0 + s["bottom"]

    def x(key: str) -> float:
        return round(x0 + slot * (quarter_index(key) - first + 0.5), 2)

    def y(share: float) -> float:
        return round(py0 - (py0 - py1) * share, 2)

    parts = _open(kind, "timeline", s["width"], height, words, chart_id)
    for share in SHARE_TICKS:
        cls = "share-axis" if share == 0 else "share-grid"
        parts.append(f'<line class="{cls}" x1="{x0:g}" x2="{x1:g}" y1="{y(share):g}" y2="{y(share):g}"/>')
        parts.append(
            f'<text class="share-tick" x="{x0 - 6:g}" y="{y(share) + font * 0.35:g}" text-anchor="end">'
            f"{int(share * 100)}%</text>"
        )
    first_year, last_year = first // 4, last // 4
    for year in range(first_year + (-first_year % year_step), last_year + 1, year_step):
        left = round(x0 + slot * (year * 4 - first), 2)
        if left < x0 - 0.01:
            continue
        parts.append(f'<line class="share-axis" x1="{left:g}" x2="{left:g}" y1="{py0:g}" y2="{py0 + 5:g}"/>')
        parts.append(f'<text class="share-tick" x="{left:g}" y="{py0 + 6 + font:g}" text-anchor="middle">{year}</text>')
    if overall is not None:
        parts += _overall_h(x0, x1, y(overall), words, overall)
    tallest = max(row["n"] for row in rows) or 1
    parts.append(f'<line class="share-axis" x1="{x0:g}" x2="{x1:g}" y1="{sy0:g}" y2="{sy0:g}"/>')
    parts.append(
        f'<text class="share-tick" x="{x0 - 6:g}" y="{sy1 + font * 0.7:g}" text-anchor="end">{tallest:,}</text>'
    )
    parts.append(f'<text class="share-note" x="{x0:g}" y="{sy1 - 6:g}">{words["strip"]}</text>')
    bar = max(1.0, round(slot * 0.72, 2))
    radius = 3 if kind == "wide" else 2.4
    for row in rows:
        cx = x(row["key"])
        top = round(sy0 - s["strip"] * row["n"] / tallest, 2)
        drawn = row["share"] is not None
        state = _state(row, highlight)
        marks = [
            f'<rect class="share-n{"" if drawn else " is-few"}" x="{cx - bar / 2:g}" y="{top:g}" '
            f'width="{bar:g}" height="{sy0 - top:g}"/>'
        ]
        if drawn:
            marks.append(
                f'<line class="share-ci" x1="{cx:g}" x2="{cx:g}" y1="{y(row["lower"]):g}" y2="{y(row["upper"]):g}"/>'
            )
            marks.append(f'<circle class="share-dot" cx="{cx:g}" cy="{y(row["share"]):g}" r="{radius:g}"/>')
        parts.append(f'<g class="share-mark{state}"><title>{_mark_title(row, words)}</title>{"".join(marks)}</g>')
    parts.append("</svg>")
    return "".join(parts)


def _overall_h(x0: float, x1: float, at: float, words: dict[str, str], overall: float) -> list[str]:
    text = words["overall"].replace("{share}", percent(overall))
    return [
        f'<line class="share-ref" x1="{x0:g}" x2="{x1:g}" y1="{at:g}" y2="{at:g}"/>',
        f'<text class="share-ref-label" x="{x1:g}" y="{at - 5:g}" text-anchor="end">{text}</text>',
    ]


def ladder(
    rows: list[dict],
    kind: str,
    words: dict[str, str],
    chart_id: str,
    overall: float | None,
    highlight: str | tuple[str, ...] | None = None,
) -> str:
    """`rows` are tag or chain groups in display order, with the same fields as for `timeline`. On the narrow shape
    the label sits above its track, so long tag names keep the whole width."""
    s = LADDER[kind]
    font = FONT[kind]
    x0, x1 = s["left"], s["width"] - s["right"]
    top = s["top"]
    bottom = top + len(rows) * s["row"]
    height = bottom + s["bottom"]

    def x(share: float) -> float:
        return round(x0 + (x1 - x0) * share, 2)

    radius = 4 if kind == "wide" else 3.5
    parts = _open(kind, "ladder", s["width"], height, words, chart_id)
    for share in SHARE_TICKS:
        cls = "share-axis" if share == 0 else "share-grid"
        parts.append(f'<line class="{cls}" x1="{x(share):g}" x2="{x(share):g}" y1="{top}" y2="{bottom}"/>')
        anchor = "start" if share == 0 and kind == "narrow" else "middle"
        anchor = "end" if share == 1 else anchor
        parts.append(
            f'<text class="share-tick" x="{x(share):g}" y="{bottom + font + 6}" text-anchor="{anchor}">'
            f"{int(share * 100)}%</text>"
        )
    if overall is not None:
        text = words["overall"].replace("{share}", percent(overall))
        parts.append(f'<line class="share-ref" x1="{x(overall):g}" x2="{x(overall):g}" y1="{top}" y2="{bottom}"/>')
        parts.append(
            f'<text class="share-ref-label" x="{x1:g}" y="{bottom + font * 2 + 10}" text-anchor="end">{text}</text>'
        )
    for i, row in enumerate(rows):
        row_top = top + i * s["row"]
        track = row_top + s["label"] + (s["row"] - s["label"]) / 2
        label_x, label_y, anchor = (
            (x0 - 10, track + font * 0.35, "end") if kind == "wide" else (x0, row_top + font, "start")
        )
        state = _state(row, highlight)
        marks = [
            f'<text class="share-label" x="{label_x:g}" y="{label_y:g}" text-anchor="{anchor}">{row["label"]}</text>'
        ]
        if row["share"] is None:
            few = words["few"].replace("{n}", integer(row["n"]))
            marks.append(f'<text class="share-note" x="{x0 + 4:g}" y="{track + font * 0.35:g}">{few}</text>')
        else:
            lo, hi, dot = x(row["lower"]), x(row["upper"]), x(row["share"])
            marks.append(f'<line class="share-ci" x1="{lo:g}" x2="{hi:g}" y1="{track:g}" y2="{track:g}"/>')
            marks.append(f'<circle class="share-dot" cx="{dot:g}" cy="{track:g}" r="{radius:g}"/>')
        parts.append(f'<g class="share-mark{state}"><title>{_mark_title(row, words)}</title>{"".join(marks)}</g>')
    parts.append("</svg>")
    return "".join(parts)
