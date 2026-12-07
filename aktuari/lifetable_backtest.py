"""Does the base rate hold? A walk-forward test of the life table (ADR 0035).

For every entry year Y, the forecast of the share of Y's assets still ranked `life_table.backtest.months` after
entering is made only from what could be seen on the first day of Y: the assets that entered before Y, each watched
only up to the last snapshot before Y (the same entry and exit rules, ADR 0031), with the same Kaplan-Meier fit and
95% band (`aktuari.stats.km`). Nothing from Y or later is read: a month at or after the cut is dropped before the
fit, so an exit that only showed later is not known yet.

The forecast is then compared with what happened to Y. Only years where every asset's outcome at that age is known
are scored (no asset censored before the age), with at least `life_table.min_cohort` assets, and with at least
`life_table.min_at_risk` earlier assets still watched at the age on the cut.

Brier score (mean squared error of a probability, lower is better), per asset, over every scored year:
- walk-forward: each asset gets its year's forecast;
- overall rate in hindsight: each asset gets today's overall share at the age (`all` in the document), which uses
  the future and is the number the page leads with;
- each year's own rate: each asset gets the share of its own year, known only afterwards; no single rate per year
  can do better, so it is the floor.

Read from the life-table document (`spells` and `ranks` parts); no API call.
"""

from __future__ import annotations

from aktuari import config
from aktuari.stats.km import kaplan_meier


def _per(value: float, cfg: dict) -> int:
    return round(value * config.get(cfg, "life_table.per"))


def watched(document: dict, cut: int, cfg: dict) -> tuple[list[int], list[bool]]:
    """Durations and exits of the assets that entered on or before snapshot `cut`, watched only up to `cut`."""
    keep_after = 0 if config.get(cfg, "life_table.exclude_first_snapshot") else -1
    missing = config.get(cfg, "life_table.exit_after_missing")
    durations, exited = [], []
    for _asset_id, first, ranks in document["ranks"]["rows"]:
        if first <= keep_after or first > cut:
            continue
        last = max(first + i for i, rank in enumerate(ranks[: cut - first + 1]) if rank)
        gone = last <= cut - missing
        durations.append((last if gone else cut) - first + 1)
        exited.append(gone)
    return durations, exited


def outcomes(document: dict, cfg: dict) -> dict[str, list[int | None]]:
    """Per entry year: 1 still ranked past the age, 0 left by it, None not known yet (watched less than the age)."""
    months = config.get(cfg, "life_table.backtest.months")
    keep_after = 0 if config.get(cfg, "life_table.exclude_first_snapshot") else -1
    missing = config.get(cfg, "life_table.exit_after_missing")
    last_index = len(document["dates"]) - 1
    out: dict[str, list[int | None]] = {}
    fields = document["fields"]
    at_first, at_last = fields.index("first"), fields.index("last")
    for row in document["assets"]:
        first, last = row[at_first], row[at_last]
        if first <= keep_after:
            continue
        gone = last <= last_index - missing
        duration = (last if gone else last_index) - first + 1
        known = gone or duration > months
        out.setdefault(document["dates"][first][:4], []).append((1 if duration > months else 0) if known else None)
    return out


def forecast(document: dict, cut: int, cfg: dict) -> dict | None:
    """The share still ranked at the age, seen from snapshot `cut`; None when too few earlier assets reach it."""
    months = config.get(cfg, "life_table.backtest.months")
    durations, exited = watched(document, cut, cfg)
    if sum(1 for d in durations if d >= months) < config.get(cfg, "life_table.min_at_risk"):
        return None
    curve = kaplan_meier(durations, exited, confidence=config.get(cfg, "definitions.confidence_level"))
    s, lo, hi = curve.at(months)
    return {"s": s, "lo": lo, "hi": hi, "n": len(durations), "at_risk": sum(1 for d in durations if d >= months)}


def _brier(pairs: list[tuple[float, int]]) -> float:
    return sum((p - o) ** 2 for p, o in pairs) / len(pairs)


def compute(document: dict, cfg: dict) -> dict | None:
    """{months, years: [...], brier: {walk_forward, overall, own}, n, below, inside, above, since}; None without
    ranks. `since` = the first of the last run of at least two years that all came in lower than forecast."""
    if not document.get("ranks", {}).get("rows"):
        return None
    months = config.get(cfg, "life_table.backtest.months")
    overall = next((h["s"] for h in document["all"].get("horizons", []) if h["months"] == months), None)
    starts = {}
    for i, day in enumerate(document["dates"]):
        starts.setdefault(day[:4], i)
    years, walk, hind, own = [], [], [], []
    for year, results in sorted(outcomes(document, cfg).items()):
        if len(results) < config.get(cfg, "life_table.min_cohort") or None in results or starts[year] == 0:
            continue
        seen = forecast(document, starts[year] - 1, cfg)
        if seen is None:
            continue
        actual = sum(results) / len(results)
        side = "below" if actual < seen["lo"] else ("above" if actual > seen["hi"] else "inside")
        years.append(
            {
                "year": year,
                "n": len(results),
                "cut": document["dates"][starts[year] - 1],
                "seen_from": seen["n"],
                "per": _per(seen["s"], cfg),
                "lo": _per(seen["lo"], cfg),
                "hi": _per(seen["hi"], cfg),
                "actual": _per(actual, cfg),
                "side": side,
            }
        )
        walk += [(seen["s"], o) for o in results]
        hind += [(overall, o) for o in results] if overall is not None else []
        own += [(actual, o) for o in results]
    if not years:
        return None
    run = 0
    while run < len(years) and years[-1 - run]["side"] == "below":
        run += 1
    return {
        "months": months,
        "years": years,
        "n": len(walk),
        "brier": {
            "walk_forward": round(_brier(walk), 4),
            "overall": round(_brier(hind), 4) if hind else None,
            "own": round(_brier(own), 4),
        },
        "since": years[-run]["year"] if run >= 2 else None,
        **{side: sum(1 for y in years if y["side"] == side) for side in ("below", "inside", "above")},
    }


def section(ctx) -> str:
    """The section `id="walk-forward"` of `/jadual-hayat/`; empty when there is nothing to score."""
    from aktuari.site.fmt import esc, integer
    from aktuari.site.pages_lifetable import _num, _source, years_text

    found = compute(ctx.life.doc, ctx.cfg)
    if found is None:
        return ""
    t, per = ctx.t, integer(config.get(ctx.cfg, "life_table.per"))
    age = years_text(ctx, found["months"])
    rows = "".join(
        "<tr>"
        + f'<th scope="row">{esc(y["year"])}</th>'
        + "".join(
            f"<td>{cell}</td>"
            for cell in (
                integer(y["n"]),
                esc(y["cut"]),
                integer(y["seen_from"]),
                f"{integer(y['per'])} <small>{integer(y['lo'])}–{integer(y['hi'])}</small>",
                integer(y["actual"]),
                t("life.wf_" + y["side"]),
            )
        )
        + "</tr>"
        for y in found["years"]
    )
    brier = found["brier"]
    verdict = t(
        "life.wf_verdict",
        outside=_num(ctx, str(found["below"] + found["above"])),
        years=_num(ctx, str(len(found["years"]))),
        below=found["below"],
        above=found["above"],
    )
    if found["since"]:
        verdict += " " + t("life.wf_since", year=esc(found["since"]))
    worse = brier["overall"] is not None and brier["walk_forward"] > brier["overall"]
    head = "".join(
        f'<th scope="col">{t(key, per=per)}</th>'
        for key in (
            "life.col_entered",
            "life.col_n",
            "life.wf_col_cut",
            "life.wf_col_from",
            "life.wf_col_forecast",
            "life.wf_col_actual",
            "life.wf_col_result",
        )
    )
    return f"""
<section aria-labelledby="walk-forward">
  <h2 id="walk-forward">{t("life.wf_title")}</h2>
  <p>{t("life.wf_text", per=per, age=age)}</p>
  <p><strong>{verdict}</strong> {t("life.wf_worse" if worse else "life.wf_better")}</p>
  <div class="scroll" tabindex="0" role="region" aria-labelledby="walk-forward">
  <table class="groups" aria-describedby="l-wf-note"><thead><tr>{head}</tr></thead>
  <tbody>{rows}</tbody></table></div>
  <p class="caption" id="l-wf-note">{
        t(
            "life.wf_brier",
            n=integer(found["n"]),
            walk=f"{brier['walk_forward']:.4f}",
            overall="-" if brier["overall"] is None else f"{brier['overall']:.4f}",
            own=f"{brier['own']:.4f}",
        )
    } {t("life.wf_caption", min=integer(config.get(ctx.cfg, "life_table.min_cohort")), age=age, link=_source(ctx))}</p>
</section>"""
