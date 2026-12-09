"""The names behind the first cell of the rank-band table (ADR 0052).

The rank-band table (`aktuari.rank_hazard`, ADR 0038) gives one rate per cell. Its first cell - assets in the first
rank band (#1-#100 with the shipped config) in the first age band (their first 12 months ranked) - is a small number
(4.8% on the live data), and a reader asks which coins it is made of. This module lists them, from the same walk, the
same exit rule and the same cell (no API call, no second definition):

- an asset is listed when at least one of its observations in that cell is an event (it left the ranking within the
  window, `rank_hazard.window_months`);
- for its first such observation t: the month it was first ranked, its best rank from that month up to the last month
  it was ranked before leaving, and that last month (the latest ranked month of t .. t+w-m; the last m months of the
  window are empty by the exit rule). Later returns are not read here; its asset page shows them.

Order: best rank first, then the month first ranked. At most `rank_hazard.top_exits_max` rows are shown; the heading
counts all of them. The list sits in a closed `<details>` under the table `id="rank-outcomes"` of `/jadual-hayat/`.
The cell's rate is a share of MONTHS (events / observations), not of coins, so the text gives both counts of the cell
and the number of coins separately, and links to the rank-band table by its anchor.
"""

from __future__ import annotations

from aktuari import config, rank_hazard
from aktuari.site.fmt import esc, integer

ANCHOR = "top100-exits"
ANCHOR_TABLE = "rank-bands"  # the rank-band table whose first cell this list explains (pages_rankbands.ANCHOR)


def compute(document: dict, cfg: dict) -> list[dict]:
    """[{id, first, best, last}] (snapshot indexes for first/last), every asset with an event in the first cell, in
    the order shown; [] without a `ranks` part."""
    rows = {row[0]: row for row in document.get("ranks", {}).get("rows") or []}
    rank_bands = config.get(cfg, "rank_hazard.rank_bands")
    age_bands = config.get(cfg, "rank_hazard.age_bands_months")
    window = config.get(cfg, "rank_hazard.window_months")
    missing = config.get(cfg, "life_table.exit_after_missing")
    found: dict[int, dict] = {}
    for asset_id, t, rank, age, end in rank_hazard.walk(document, cfg):
        if asset_id in found or any(end):
            continue
        if rank_hazard.band_index(rank, rank_bands) or rank_hazard.band_index(age, age_bands):
            continue
        _id, first, ranks = rows[asset_id]
        before = ranks[: t - first + window - missing + 1]
        last = max(i for i, r in enumerate(before) if r)
        found[asset_id] = {"id": asset_id, "first": first, "best": min(r for r in before if r), "last": first + last}
    return sorted(found.values(), key=lambda row: (row["best"], row["first"], row["id"]))


def found(ctx) -> list[dict] | None:
    """The list of this build (computed once), or None without a life table or monthly ranks."""
    life = ctx.life
    if life is None or not life.doc.get("ranks", {}).get("rows"):
        return None
    if not hasattr(life, "top100_exits"):
        life.top100_exits = compute(life.doc, ctx.cfg)
    return life.top100_exits


def _name(ctx, asset_id: int) -> str:
    """A link to the asset's page with its name and symbol; plain text with its id when it is not in the catalogue
    (some 2013 ids are in old rankings only, and have no page to link to)."""
    from aktuari.site.pages_assets import any_asset_href

    row = ctx.assets.by_id.get(asset_id) if ctx.assets is not None else None
    if row is None:
        return f'<span class="muted">{ctx.t("exits.no_name", id=asset_id)}</span>'
    return f'<a href="{any_asset_href(ctx, row)}">{esc(row["name"])}</a> <small>{esc(row["symbol"])}</small>'


def section(ctx, table: dict) -> str:
    """The `<details id="top100-exits">` under the rank-band tables; empty when the list is empty or not built.
    `table` is the rank-band table (`rank_hazard.compute`), for the cell's rate and band words."""
    from aktuari.site.pages_rankbands import age_words, pct, rank_words

    listed = found(ctx)
    cell = next((r for r in table["cells"] if r[0] == 0 and r[1] == 0 and r[5] is not None), None)
    if not listed or cell is None:
        return ""
    t, dates = ctx.t, ctx.life.doc["dates"]
    shown = listed[: config.get(ctx.cfg, "rank_hazard.top_exits_max")]
    words = {
        "n": integer(len(listed)),
        "all": integer(cell[4]),
        "observations": integer(cell[2]),
        "events": integer(cell[3]),
        "rate": pct(cell[5]),
        "ranks": rank_words(ctx, table, 0),
        "ages": age_words(ctx, table, 0),
        "window": integer(table["window_months"]),
    }
    table_link = f'<a href="#{ANCHOR_TABLE}">{t("exits.table_link")}</a>'
    more = "" if len(shown) == len(listed) else t("exits.shown", shown=integer(len(shown)), **words)
    head = "".join(f'<th scope="col">{t(f"exits.col_{k}")}</th>' for k in ("name", "first", "best", "last"))
    rows = "".join(
        f'<tr><th scope="row">{_name(ctx, r["id"])}</th><td>{esc(dates[r["first"]])}</td>'
        f"<td>#{integer(r['best'])}</td><td>{esc(dates[r['last']])}</td></tr>"
        for r in shown
    )
    return f"""
  <details class="exits" id="{ANCHOR}">
  <summary>{t("exits.summary", **words)}</summary>
  <p>{t("exits.text", link=table_link, **words)}{f" {more}" if more else ""}</p>
  <div class="scroll" tabindex="0" role="region" aria-label="{esc(t("exits.label", **words))}">
  <table class="groups top100-exits"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>
  </details>"""
