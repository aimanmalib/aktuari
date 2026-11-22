"""Kaplan–Meier step chart as inline SVG, drawn at build time. Colours come from CSS tokens, never from this file."""

from __future__ import annotations

import math
from dataclasses import dataclass

# Plot geometry in viewBox units. Two shapes: the wide one for desktop, the narrow one keeps text legible on phones.
SHAPES = {
    "wide": {"width": 720, "height": 340, "left": 52, "right": 20, "top": 18, "bottom": 46, "font": 13},
    "narrow": {"width": 360, "height": 300, "left": 42, "right": 14, "top": 16, "bottom": 44, "font": 13},
}
Y_TICKS = (0.0, 0.25, 0.5, 0.75, 1.0)


@dataclass(frozen=True)
class Frame:
    shape: dict
    t_max: float

    @property
    def x0(self) -> float:
        return self.shape["left"]

    @property
    def x1(self) -> float:
        return self.shape["width"] - self.shape["right"]

    @property
    def y0(self) -> float:
        return self.shape["height"] - self.shape["bottom"]

    @property
    def y1(self) -> float:
        return self.shape["top"]

    def x(self, months: float) -> float:
        return round(self.x0 + (self.x1 - self.x0) * min(months, self.t_max) / self.t_max, 2)

    def y(self, share: float) -> float:
        return round(self.y0 - (self.y0 - self.y1) * share, 2)


def axis_max(max_months: float, tick: int) -> float:
    return max(tick, math.ceil(max_months / tick) * tick)


def thin(points: list[list[float]], t_max: float, columns: float) -> list[list[float]]:
    """Keep the first point and the last point in each plot column. The curve is a step function that only falls, so
    the dropped points change nothing a reader can see; the page stays small for catalogues of thousands of assets."""
    if len(points) <= 2:
        return points
    kept: dict[int, list[float]] = {}
    for point in points[1:]:
        kept[int(min(point[0], t_max) / t_max * columns)] = point
    return [points[0], *kept.values()]


def step_path(frame: Frame, times: list[float], values: list[float], end: float) -> list[tuple[float, float]]:
    """Vertices of a right-continuous step function from times[0] to `end`."""
    vertices = [(frame.x(times[0]), frame.y(values[0]))]
    for t, v in zip(times[1:], values[1:], strict=True):
        vertices.append((frame.x(t), vertices[-1][1]))
        vertices.append((frame.x(t), frame.y(v)))
    vertices.append((frame.x(end), vertices[-1][1]))
    return vertices


def _d(vertices: list[tuple[float, float]], close: bool = False) -> str:
    head, *rest = vertices
    body = " ".join(f"L{x:g} {y:g}" for x, y in rest)
    return f"M{head[0]:g} {head[1]:g} {body}{' Z' if close else ''}"


def render(
    curve: dict, kind: str, tick: int, labels: dict[str, str], chart_id: str, max_months: float | None = None
) -> str:
    """One SVG. `labels` holds escaped text: title, desc, axis_x, at (with {s} and {m}), median (with {m}).
    `max_months` widens the time axis, so that charts shown side by side share one scale."""
    shape = SHAPES[kind]
    frame = Frame(shape, axis_max(max(curve["max_months"], max_months or 0), tick))
    points = thin(curve["points"], frame.t_max, frame.x1 - frame.x0)
    times = [p[0] for p in points]
    end = curve["max_months"]
    line = step_path(frame, times, [p[1] for p in points], end)
    upper = step_path(frame, times, [p[3] for p in points], end)
    lower = step_path(frame, times, [p[2] for p in points], end)
    band = upper + list(reversed(lower))
    font = shape["font"]
    parts = [
        f'<svg class="km km-{kind}" viewBox="0 0 {shape["width"]} {shape["height"]}" role="img" '
        f'aria-labelledby="{chart_id}-t {chart_id}-d" data-x0="{frame.x0}" data-x1="{frame.x1}" '
        f'data-y0="{frame.y0}" data-y1="{frame.y1}" data-tmax="{frame.t_max:g}" style="font-size:{font}px">',
        f'<title id="{chart_id}-t">{labels["title"]}</title><desc id="{chart_id}-d">{labels["desc"]}</desc>',
    ]
    parts += _grid(frame, tick, font)
    parts.append(f'<path class="km-band" d="{_d(band, close=True)}"/>')
    parts.append(f'<path class="km-line" d="{_d(line)}"/>')
    parts += _median(frame, curve["median"][0], labels)
    parts += _horizons(frame, curve["horizons"], labels, kind)
    parts.append(
        f'<text class="km-axis-title" x="{frame.x1:g}" y="{shape["height"] - 6}" text-anchor="end">'
        f"{labels['axis_x']}</text>"
    )
    parts.append(
        f'<line class="km-cross" x1="0" x2="0" y1="{frame.y1:g}" y2="{frame.y0:g}" visibility="hidden"/>'
        f'<circle class="km-cross-dot" r="4.5" cx="0" cy="0" visibility="hidden"/>'
        f'<rect class="km-hit" x="{frame.x0:g}" y="{frame.y1:g}" width="{frame.x1 - frame.x0:g}" '
        f'height="{frame.y0 - frame.y1:g}"/>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _grid(frame: Frame, tick: int, font: int) -> list[str]:
    out = []
    for share in Y_TICKS:
        y = frame.y(share)
        cls = "km-axis" if share == 0 else "km-grid"
        out.append(f'<line class="{cls}" x1="{frame.x0:g}" x2="{frame.x1:g}" y1="{y:g}" y2="{y:g}"/>')
        out.append(
            f'<text class="km-tick" x="{frame.x0 - 8:g}" y="{y + font * 0.35:g}" text-anchor="end">'
            f"{int(share * 100)}%</text>"
        )
    month = 0
    while month <= frame.t_max + 1e-9:
        x = frame.x(month)
        out.append(f'<line class="km-axis" x1="{x:g}" x2="{x:g}" y1="{frame.y0:g}" y2="{frame.y0 + 5:g}"/>')
        out.append(f'<text class="km-tick" x="{x:g}" y="{frame.y0 + 6 + font:g}" text-anchor="middle">{month}</text>')
        month += tick
    return out


def _median(frame: Frame, median: float | None, labels: dict[str, str]) -> list[str]:
    if median is None:
        return []
    x, y = frame.x(median), frame.y(0.5)
    text = labels["median"].replace("{m}", f"{median:.1f}")
    return [
        f'<path class="km-guide" d="M{frame.x0:g} {y:g} H{x:g} V{frame.y0:g}"/>',
        f'<text class="km-note" x="{x + 6:g}" y="{frame.y0 - 6:g}">{text}</text>',
    ]


def _horizons(frame: Frame, rows: list[dict], labels: dict[str, str], kind: str) -> list[str]:
    out = []
    for row in rows:
        x, y = frame.x(row["months"]), frame.y(row["survival"])
        if row["months"] > frame.t_max:
            continue
        out.append(f'<circle class="km-mark" cx="{x:g}" cy="{y:g}" r="4"/>')
        share = f"{row['survival'] * 100:.1f}%"
        text = share if kind == "narrow" else labels["at"].replace("{s}", share).replace("{m}", str(row["months"]))
        out.append(f'<text class="km-label" x="{x + 7:g}" y="{y - 8:g}">{text}</text>')
    return out
