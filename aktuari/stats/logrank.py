"""Log-rank test for two or more groups, with the chi-squared tail probability computed on the standard library.

For k groups the statistic is Z' V^-1 Z over the first k - 1 groups, where Z_j = observed - expected events in group
j and V is the hypergeometric covariance summed over event times; it has k - 1 degrees of freedom. Two groups give
the familiar (O - E)^2 / Var form.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

_EPS = 1e-15
_MAX_ITER = 10_000


class LogRankUndefined(ValueError):
    """The statistic does not exist for these data: no events at all, or a variance of zero (every event falls where
    only one group is at risk). Callers skip the test and say why; they do not report a p-value."""


@dataclass(frozen=True)
class LogRankResult:
    groups: tuple[str, ...]
    observed: tuple[int, ...]
    expected: tuple[float, ...]
    statistic: float
    df: int
    p_value: float


def _gamma_p_series(a: float, x: float) -> float:
    term = total = 1.0 / a
    ap = a
    for _ in range(_MAX_ITER):
        ap += 1
        term *= x / ap
        total += term
        if abs(term) < abs(total) * _EPS:
            break
    return total * math.exp(-x + a * math.log(x) - math.lgamma(a))


def _gamma_q_fraction(a: float, x: float) -> float:
    # Modified Lentz evaluation of the continued fraction for the upper incomplete gamma function.
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, _MAX_ITER):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < _EPS:
            break
    return h * math.exp(-x + a * math.log(x) - math.lgamma(a))


def chi2_sf(x: float, df: int) -> float:
    """P(X >= x) for X chi-squared with `df` degrees of freedom (regularised upper incomplete gamma Q(df/2, x/2))."""
    if df < 1:
        raise ValueError("df must be at least 1")
    if x <= 0:
        return 1.0
    a, h = df / 2, x / 2
    if h < a + 1:
        return max(0.0, 1.0 - _gamma_p_series(a, h))
    return _gamma_q_fraction(a, h)


def _solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    """Solve matrix @ x = vector by Gaussian elimination with partial pivoting."""
    size = len(vector)
    rows = [row[:] + [vector[i]] for i, row in enumerate(matrix)]
    for col in range(size):
        pivot = max(range(col, size), key=lambda r: abs(rows[r][col]))
        if abs(rows[pivot][col]) < 1e-300:
            raise LogRankUndefined("covariance matrix is singular (no group comparison is possible at any event time)")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for r in range(col + 1, size):
            f = rows[r][col] / rows[col][col]
            for k in range(col, size + 1):
                rows[r][k] -= f * rows[col][k]
    x = [0.0] * size
    for r in range(size - 1, -1, -1):
        x[r] = (rows[r][size] - sum(rows[r][k] * x[k] for k in range(r + 1, size))) / rows[r][r]
    return x


def logrank(groups: Mapping[str, tuple[Iterable[float], Iterable[bool | int]]]) -> LogRankResult:
    """Test whether the survival curves of the named groups differ. `groups[name] = (durations, events)`."""
    names = tuple(groups)
    if len(names) < 2:
        raise ValueError("log-rank needs at least two groups")
    size = len(names)
    deaths: list[Counter[float]] = []
    exits: list[Counter[float]] = []
    for name in names:
        durations, events = groups[name]
        pairs = [(float(t), bool(e)) for t, e in zip(durations, events, strict=True)]
        if not pairs:
            raise ValueError(f"group {name!r} is empty")
        deaths.append(Counter(t for t, e in pairs if e))
        exits.append(Counter(t for t, _ in pairs))

    at_risk = [sum(c.values()) for c in exits]
    observed = [sum(c.values()) for c in deaths]
    if not any(observed):
        raise LogRankUndefined("no events in any group")
    expected = [0.0] * size
    cov = [[0.0] * size for _ in range(size)]
    for t in sorted(set().union(*exits)):
        n = sum(at_risk)
        d = sum(c[t] for c in deaths)
        if d:
            for j in range(size):
                expected[j] += at_risk[j] * d / n
            if n > 1:
                factor = d * (n - d) / (n * n * (n - 1))
                for j in range(size):
                    for k in range(size):
                        cov[j][k] += factor * at_risk[j] * ((n if j == k else 0) - at_risk[k])
        for j in range(size):
            at_risk[j] -= exits[j][t]

    z = [o - e for o, e in zip(observed, expected, strict=True)][:-1]
    v = [row[:-1] for row in cov[:-1]]
    statistic = sum(zi * xi for zi, xi in zip(z, _solve(v, z), strict=True))
    df = size - 1
    return LogRankResult(
        groups=names,
        observed=tuple(observed),
        expected=tuple(expected),
        statistic=statistic,
        df=df,
        p_value=chi2_sf(statistic, df),
    )
