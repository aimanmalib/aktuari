"""The life table as inline SVG, drawn at build time (ADR 0031). Colours come from CSS tokens (life.css).

One chart: of every 1,000 assets that entered the monthly ranking, how many are still ranked at each age in months.
The curve of all entries is drawn with its 95% band; under it, one thin step line per entry year large enough for a
curve; the entry years the page compares in words (`marked`) are drawn stronger, with the year at the end of
their line. A dashed rule marks the headline age, with the all-entries value at that age. Each line carries a <title>
with its numbers; the life table under the chart holds the same numbers for reading.
"""

from __future__ import annotations

SHAPES = {
    "wide": {"width": 720, "left": 46, "right": 64, "top": 24, "plot": 300, "bottom": 46, "font": 13, "year_step": 1},
    "narrow": {"width": 360, "left": 36, "right": 14, "top": 22, "plot": 230, "bottom": 44, "font": 12, "year_step": 2},
}
TICKS = (0, 250, 500, 750, 1000)


def _step_path(points: list[list[int]], x, y) -> str:
    """A right-continuous step line through [months, per, ...] points (one per month)."""
    first = points[0]
    parts = [f"M{x(first[0]):g} {y(first[1]):g}"]
    for previous, point in zip(points, points[1:], strict=False):
        parts.append(f"H{x(point[0]):g}")
        if point[1] != previous[1]:
            parts.append(f"V{y(point[1]):g}")
    return "".join(parts)


def _band_path(points: list[list[int]], x, y) -> str:
    """The 95% band as one closed shape: along the upper bound, back along the lower bound, both as steps."""
    upper = [f"M{x(points[0][0]):g} {y(points[0][3]):g}"]
    for point in points[1:]:
        upper.append(f"H{x(point[0]):g}V{y(point[3]):g}")
    lower = []
    for point, previous in zip(reversed(points), list(reversed(points))[1:], strict=False):
        lower.append(f"V{y(point[2]):g}H{x(previous[0]):g}")
    lower.append(f"V{y(points[0][2]):g}Z")
    return "".join(upper) + "".join(lower)


def render(life: dict, kind: str, words: dict, chart_id: str, headline_months: int, marked: tuple = ()) -> str:
    """`life` is the life-table document; `words` holds escaped text: title, desc, axis_x, axis_y, all (line title
    with {per} and {months}), year (with {year}, {n}, {per}, {months}), marker (with {per}) and years (tick text with
    {n})."""
    s = SHAPES[kind]
    font = s["font"]
    curves = [y for y in life["years"] if y.get("curve")]
    reach = max(point[0] for point in life["all"]["curve"])
    x0, x1 = s["left"], s["width"] - s["right"]
    py0, py1 = s["top"] + s["plot"], s["top"]
    height = py0 + s["bottom"]

    def x(months: float) -> float:
        return round(x0 + (x1 - x0) * months / reach, 2)

    def y(per: float) -> float:
        return round(py0 - (py0 - py1) * per / 1000, 2)

    parts = [
        f'<svg class="life life-{kind}" viewBox="0 0 {s["width"]} {height:g}" role="img" '
        f'aria-labelledby="{chart_id}-t {chart_id}-d" style="font-size:{font}px">',
        f'<title id="{chart_id}-t">{words["title"]}</title><desc id="{chart_id}-d">{words["desc"]}</desc>',
    ]
    for per in TICKS:
        cls = "life-axis" if per == 0 else "life-grid"
        parts.append(f'<line class="{cls}" x1="{x0:g}" x2="{x1:g}" y1="{y(per):g}" y2="{y(per):g}"/>')
        parts.append(
            f'<text class="life-tick" x="{x0 - 6:g}" y="{y(per) + font * 0.35:g}" text-anchor="end">{per}</text>'
        )
    for year in range(0, reach // 12 + 1, s["year_step"]):
        at = x(year * 12)
        parts.append(f'<line class="life-axis" x1="{at:g}" x2="{at:g}" y1="{py0:g}" y2="{py0 + 5:g}"/>')
        label = words["years"].replace("{n}", str(year)) if year else "0"
        parts.append(f'<text class="life-tick" x="{at:g}" y="{py0 + 6 + font:g}" text-anchor="middle">{label}</text>')
    parts.append(f'<text class="life-note" x="{x0:g}" y="{py1 - 6:g}">{words["axis_y"]}</text>')
    parts.append(
        f'<text class="life-note" x="{x1:g}" y="{py0 + 6 + font * 2.2:g}" text-anchor="end">{words["axis_x"]}</text>'
    )
    # Marked years last, so their lines sit over the quiet ones.
    ends: list[str] = []
    for cohort in sorted(curves, key=lambda c: c["year"] in marked):
        at = _value(cohort["curve"], headline_months)
        title = (
            words["year"]
            .replace("{year}", cohort["year"])
            .replace("{n}", f"{cohort['n']:,}")
            .replace("{per}", "-" if at is None else str(at))
            .replace("{months}", str(headline_months))
        )
        path = _step_path(cohort["curve"], x, y)
        if cohort["year"] not in marked:
            parts.append(f'<g class="life-year"><title>{title}</title><path d="{path}"/></g>')
            continue
        end = cohort["curve"][-1]
        ex, ey = x(end[0]), y(end[1])
        anchor, dx = ("start", 6) if x1 - ex > font * 2.6 else ("end", -2)
        parts.append(f'<g class="life-year life-mark"><title>{title}</title><path d="{path}"/></g>')
        # The year names go on top of every line, the all-entries curve included.
        ends.append(
            f'<text class="life-end" x="{ex + dx:g}" y="{ey - 5:g}" text-anchor="{anchor}">{cohort["year"]}</text>'
        )
    whole = life["all"]["curve"]
    marker = _value(whole, headline_months)
    title = words["all"].replace("{per}", str(marker)).replace("{months}", str(headline_months))
    parts.append(
        f'<g class="life-all"><title>{title}</title><path class="life-band" d="{_band_path(whole, x, y)}"/>'
        f'<path class="life-line" pathLength="1" d="{_step_path(whole, x, y)}"/></g>'
    )
    if marker is not None:
        mx, my = x(headline_months), y(marker)
        anchor, dx = ("start", 8) if kind == "wide" else ("start", 6)
        parts.append(f'<line class="life-ref" x1="{mx:g}" x2="{mx:g}" y1="{py1:g}" y2="{py0:g}"/>')
        parts.append(f'<circle class="life-dot" cx="{mx:g}" cy="{my:g}" r="4.5"/>')
        parts.append(
            f'<text class="life-label" x="{mx + dx:g}" y="{my - 8:g}" text-anchor="{anchor}">'
            f"{words['marker'].replace('{per}', str(marker))}</text>"
        )
    parts.extend(ends)
    parts.append("</svg>")
    return "".join(parts)


def _value(curve: list[list[int]], months: int) -> int | None:
    """Per 1,000 at `months` on a monthly curve, or None beyond its reach."""
    for point in curve:
        if point[0] == months:
            return point[1]
    return None
