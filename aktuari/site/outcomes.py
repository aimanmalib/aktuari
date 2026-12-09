"""Where they were 12 months later, on the site (ADR 0051).

`aktuari.rank_outcomes` splits the rank-band observations into four outcomes at the end of the window. This module
shows them:
- the table `id="rank-outcomes"` inside the section `#rank-bands` of `/jadual-hayat/`: one row per rank band (all ages
  together), a stacked bar and the four shares;
- one stacked bar with its key inside the "Coins like this one" card (`aktuari.site.likethis`), for the asset's own
  cell (the same cell as the card's rate, so its first share is that rate);
- the shares per cell for the client asset page (`asset-client.js` reads them; no second computation there).

A share that a band cannot have (a higher band from the top band, a lower one from the open last band) is printed as a
dash with its reason as the title, not as 0%.
"""

from __future__ import annotations

from aktuari import config, rank_outcomes
from aktuari.site.fmt import integer
from aktuari.site.pages_rankbands import pct, rank_words

ANCHOR = "rank-outcomes"
CLASSES = ("out-gone", "out-lower", "out-same", "out-higher")


def found(ctx) -> dict | None:
    """The outcome table of this build, or None without a life table or monthly ranks (computed once per build)."""
    life = ctx.life
    if life is None:
        return None
    if not hasattr(life, "rank_outcomes"):
        life.rank_outcomes = rank_outcomes.compute(life.doc, ctx.cfg)
    return life.rank_outcomes


def possible(kind: int, band: int, bands: int) -> bool:
    """False for an outcome the band cannot have: higher from the top band, lower from the open last band."""
    return not ((kind == 3 and band == 0) or (kind == 1 and band == bands - 1))


def bar(shares: list[float]) -> str:
    """The stacked bar: four parts, widths in percent of the track; zero parts are left out."""
    parts = "".join(
        f'<i class="{cls}" style="width:{share * 100:.2f}%"></i>'
        for cls, share in zip(CLASSES, shares, strict=True)
        if share > 0
    )
    return f'<span class="out-bar" aria-hidden="true">{parts}</span>'


def _keyed(cls: str, label: str) -> str:
    """A label with its swatch; the swatch and the first word never break apart in a narrow table head."""
    first, _, rest = label.partition(" ")
    swatch = f'<span class="out-sw {cls}" aria-hidden="true"></span>'
    return f'<span class="nobr">{swatch}{first}</span>' + (f" {rest}" if rest else "")


def card_part(ctx, band: int, age: int) -> str:
    """The bar and its key for one cell of the card; '' when the cell has no shares."""
    table = found(ctx)
    shares = rank_outcomes.lookup(table, band, age) if table else None
    if shares is None:
        return ""
    t, bands = ctx.t, len(config.get(ctx.cfg, "rank_hazard.rank_bands"))
    keys = "".join(
        f'<li><span class="out-sw {cls}" aria-hidden="true"></span>{t(f"outcomes.{kind}")} <b>{pct(share)}%</b></li>'
        for i, (cls, kind, share) in enumerate(zip(CLASSES, rank_outcomes.OUTCOMES, shares, strict=True))
        if possible(i, band, bands)
    )
    return f"""
  <div class="like-outcomes">
  <p class="out-q">{t("outcomes.card", window=integer(table["window_months"]))}</p>
  {bar(shares)}
  <ul class="out-key">{keys}</ul>
  </div>"""


def section(ctx) -> str:
    """The table `id="rank-outcomes"` (an h3 inside `#rank-bands`); empty without monthly ranks."""
    table = found(ctx)
    if table is None:
        return ""
    t = ctx.t
    bounds = {"rank_bands": config.get(ctx.cfg, "rank_hazard.rank_bands")}
    bands = len(bounds["rank_bands"])
    head = (
        f'<th scope="col">{t("bands.col_rank")}</th><th scope="col">{t("outcomes.col_split")}</th>'
        + "".join(
            f'<th scope="col">{_keyed(cls, t(f"outcomes.{kind}"))}</th>'
            for cls, kind in zip(CLASSES, rank_outcomes.OUTCOMES, strict=True)
        )
        + f'<th scope="col">{t("outcomes.col_assets")}</th>'
    )

    def share(i: int, band: int, value: float) -> str:
        if not possible(i, band, bands):
            return f'<td><span class="muted" title="{t("outcomes.none")}">–</span></td>'
        return f"<td>{pct(value)}%</td>"

    rows = "".join(
        f'<tr><th scope="row">{rank_words(ctx, bounds, band, keep_whole=True)}</th><td>{bar(shares)}</td>'
        + "".join(share(i, band, v) for i, v in enumerate(shares))
        + f"<td>{integer(assets)}</td></tr>"
        for band, _n, assets, _counts, shares in table["by_band"]
        if shares is not None
    )
    window = integer(table["window_months"])
    missing = integer(config.get(ctx.cfg, "life_table.exit_after_missing"))
    return f"""
  <h3 id="{ANCHOR}">{t("outcomes.title", window=window)}</h3>
  <p>{t("outcomes.text", window=window)}</p>
  <div class="scroll" tabindex="0" role="region" aria-labelledby="{ANCHOR}">
  <table class="groups rank-outcomes" aria-describedby="l-outcomes-note"><thead><tr>{head}</tr></thead>
  <tbody>{rows}</tbody></table></div>
  <p class="caption" id="l-outcomes-note">{t("outcomes.caption", missing=missing)}</p>"""


def client_data(ctx) -> dict | None:
    """The shares per cell (`"band,age"`: [four percent strings]) and the texts the client card needs."""
    table = found(ctx)
    if table is None:
        return None
    return {
        "cells": {f"{r[0]},{r[1]}": [pct(s) for s in r[5]] for r in table["cells"] if r[5] is not None},
        "widths": {f"{r[0]},{r[1]}": [round(s * 100, 2) for s in r[5]] for r in table["cells"] if r[5] is not None},
        "window": table["window_months"],
        "bands": len(config.get(ctx.cfg, "rank_hazard.rank_bands")),
        "text": {k: ctx.t.raw(f"outcomes.{k}") for k in ("card", *rank_outcomes.OUTCOMES)},
    }
