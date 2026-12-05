"""Stacked horizontal 100% bars (inline SVG). Colours come from CSS tokens.

Two uses: the fate of each historical top 100 (one bar per snapshot: now active, now inactive, and the rest, untracked
or no longer listed, in grey) and the census (one bar per year added: active, inactive, untracked). A row carries a
`label` (escaped), its counts and `n`, and may carry `title` (escaped) for the hover text of its bar.
"""

from __future__ import annotations

# "right" must hold half of the widest tick label ("100%", centred on the last grid line) at the shape's font.
SHAPES = {
    "wide": {"width": 720, "left": 92, "right": 24, "row": 22, "bar": 14, "top": 8, "bottom": 30, "font": 13},
    "narrow": {"width": 300, "left": 80, "right": 22, "row": 20, "bar": 13, "top": 8, "bottom": 28, "font": 12},
}
TICKS = (0, 25, 50, 75, 100)
SEGMENTS = (("active", ("active",)), ("inactive", ("inactive",)), ("other", ("untracked", "unknown")))
CENSUS_SEGMENTS = (("active", ("active",)), ("inactive", ("inactive",)), ("untracked", ("untracked",)))


def shares(row: dict, segments: tuple = SEGMENTS) -> list[tuple[str, float]]:
    n = row["n"] or 1
    return [(name, sum(row[s] for s in statuses) / n) for name, statuses in segments]


def render(
    rows: list[dict], kind: str, title: str, desc: str, chart_id: str, segments: tuple = SEGMENTS, note: str = ""
) -> str:
    """`note` names a row field (already formatted) drawn small after the label, such as the count of the row."""
    shape = SHAPES[kind]
    x0, x1 = shape["left"], shape["width"] - shape["right"]
    height = shape["top"] + len(rows) * shape["row"] + shape["bottom"]
    span = x1 - x0
    font = shape["font"]
    parts = [
        f'<svg class="bars bars-{kind}" viewBox="0 0 {shape["width"]} {height}" role="img" '
        f'aria-labelledby="{chart_id}-t {chart_id}-d" style="font-size:{font}px">',
        f'<title id="{chart_id}-t">{title}</title><desc id="{chart_id}-d">{desc}</desc>',
    ]
    bottom = shape["top"] + len(rows) * shape["row"]
    for tick in TICKS:
        x = round(x0 + span * tick / 100, 2)
        parts.append(f'<line class="bars-grid" x1="{x:g}" x2="{x:g}" y1="{shape["top"]}" y2="{bottom}"/>')
        parts.append(f'<text class="bars-tick" x="{x:g}" y="{bottom + font + 6}" text-anchor="middle">{tick}%</text>')
    for i, row in enumerate(rows):
        y = shape["top"] + i * shape["row"] + (shape["row"] - shape["bar"]) / 2
        baseline = y + shape["bar"] * 0.78
        label = row.get("label", row.get("date"))
        if note:
            label += f'<tspan class="bars-note" dx="0.4em">{row[note]}</tspan>'
        parts.append(f'<text class="bars-label" x="{x0 - 8}" y="{baseline:g}" text-anchor="end">{label}</text>')
        parts.append(f"<g><title>{row['title']}</title>" if row.get("title") else "<g>")
        left = 0.0
        for name, share in shares(row, segments):
            if share <= 0:
                continue
            x, width = round(x0 + span * left, 2), round(span * share, 2)
            parts.append(f'<rect class="bars-{name}" x="{x:g}" y="{y:g}" width="{width:g}" height="{shape["bar"]}"/>')
            left += share
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)
