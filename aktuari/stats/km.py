"""Kaplan–Meier survival curve with Greenwood variance and log-log ("exponential Greenwood") confidence bands.

Conventions match the reference implementation the H2 fixture was generated with (see ADR 0003):

- The timeline is 0 followed by every distinct observed duration, events and censorings alike. At a time with both
  events and censorings, the events happen first: the censored subjects are still at risk.
- S(t) is the product of (1 - d_i / n_i) over event times t_i <= t, a right-continuous step function.
- Greenwood: V(t) = sum of d_i / (n_i (n_i - d_i)) over t_i <= t, the variance of log S(t) up to S(t)^2.
- Band for log(-log S(t)): log(-log S) ± z sqrt(V) / |log S|, mapped back with S = exp(-exp(.)). Where S(t) = 1 the
  band is [1, 1]; where S(t) = 0 it is [0, 0].
- A quantile time (median: q = 0.5) is the first timeline point where the curve is at or below q; None if never.
  The median's interval is the same rule applied to the lower and to the upper band.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from statistics import NormalDist


@dataclass(frozen=True)
class KMCurve:
    """A fitted curve. All tuples are aligned with `times`, which starts at 0."""

    times: tuple[float, ...]
    at_risk: tuple[int, ...]
    events: tuple[int, ...]
    censored: tuple[int, ...]
    survival: tuple[float, ...]
    greenwood: tuple[float, ...]
    lower: tuple[float, ...]
    upper: tuple[float, ...]
    confidence: float

    @property
    def n(self) -> int:
        return self.at_risk[0]

    @property
    def n_events(self) -> int:
        return sum(self.events)

    def _index(self, t: float) -> int | None:
        i = bisect_right(self.times, t) - 1
        return i if i >= 0 else None

    def at(self, t: float) -> tuple[float, float, float]:
        """(S, lower, upper) at time t. Before the first timeline point the curve is 1."""
        i = self._index(t)
        if i is None:
            return 1.0, 1.0, 1.0
        return self.survival[i], self.lower[i], self.upper[i]

    def quantile_time(self, q: float = 0.5) -> tuple[float | None, float | None, float | None]:
        """(time, lower, upper) when the curve first falls to q or below; None where it never does."""
        return (
            _first_at_or_below(self.times, self.survival, q),
            _first_at_or_below(self.times, self.lower, q),
            _first_at_or_below(self.times, self.upper, q),
        )

    def median(self) -> tuple[float | None, float | None, float | None]:
        return self.quantile_time(0.5)


def _first_at_or_below(times: tuple[float, ...], values: tuple[float, ...], q: float) -> float | None:
    for t, v in zip(times, values, strict=True):
        if v <= q:
            return t
    return None


def z_value(confidence: float) -> float:
    if not 0 < confidence < 1:
        raise ValueError(f"confidence must be between 0 and 1, got {confidence}")
    return NormalDist().inv_cdf(1 - (1 - confidence) / 2)


def loglog_band(s: float, var: float, z: float) -> tuple[float, float]:
    """(lower, upper) of the log-log band around S with Greenwood sum `var`."""
    if s >= 1.0:
        return 1.0, 1.0
    if s <= 0.0 or math.isinf(var):
        return 0.0, 0.0
    log_s = math.log(s)
    centre = math.log(-log_s)
    half = z * math.sqrt(var) / -log_s
    return math.exp(-math.exp(centre + half)), math.exp(-math.exp(centre - half))


def kaplan_meier(durations: Iterable[float], events: Iterable[bool | int], confidence: float = 0.95) -> KMCurve:
    """Fit a curve. `events[i]` is true when subject i had the event at `durations[i]`, false when censored then."""
    pairs = [(float(t), bool(e)) for t, e in zip(durations, events, strict=True)]
    if not pairs:
        raise ValueError("no subjects")
    if any(math.isnan(t) or t < 0 for t, _ in pairs):
        raise ValueError("durations must be non-negative numbers")
    z = z_value(confidence)
    died = Counter(t for t, e in pairs if e)
    left = Counter(t for t, e in pairs if not e)

    times: list[float] = []
    at_risk: list[int] = []
    n_events: list[int] = []
    n_censored: list[int] = []
    survival: list[float] = []
    greenwood: list[float] = []
    remaining = len(pairs)
    s, var = 1.0, 0.0
    # The timeline always starts at 0; subjects observed at time 0 sit on that first point.
    for t in sorted({0.0} | set(died) | set(left)):
        d, c = died[t], left[t]
        if d:
            s *= 1 - d / remaining
            var = var + d / (remaining * (remaining - d)) if remaining > d else math.inf
        times.append(t)
        at_risk.append(remaining)
        n_events.append(d)
        n_censored.append(c)
        survival.append(s)
        greenwood.append(var)
        remaining -= d + c

    bands = [loglog_band(sv, v, z) for sv, v in zip(survival, greenwood, strict=True)]
    return KMCurve(
        times=tuple(times),
        at_risk=tuple(at_risk),
        events=tuple(n_events),
        censored=tuple(n_censored),
        survival=tuple(survival),
        greenwood=tuple(greenwood),
        lower=tuple(b[0] for b in bands),
        upper=tuple(b[1] for b in bands),
        confidence=confidence,
    )
