"""The "Coins like this one" card (ADR 0041): the first block of every asset page and of the home page hero.

It answers the question a reader brings to one asset: of the assets that held the same rank and had been ranked as
long, how many left the ranking within a year? The number is the asset's cell of the rank-band table
(`aktuari.rank_hazard`, ADR 0038/0039) - no second computation - shown with:
- its 95% interval and how many different assets the cell holds;
- two references on one scale: the top 100 at the same age (or, for a top 100 asset, the lowest rank band at the
  same age), and assets of any rank ranked at least as long (the age-only chance of the rank section, ADR 0034), so
  the card says which of the two rates printed on the page applies;
- the sentence "A base rate from past rankings, not a forecast.";
- on a static page, one sentence on how far its price stood below its earlier monthly high in the latest ranking and
  the exit rate of assets of its rank band that far below (ADR 0045; the client page leaves it out).

An asset already ranked in the first monthly ranking and still ranked today has been ranked for at least the months
since that ranking (left-censored, ADR 0049): its cell is read at that age, which in the stored rankings is the last,
open age band, and the card says so in one sentence (`first_sentence`). An asset with no rate gets the reason (never
ranked, not in the latest ranking, too few assets) and its year-added line from the census instead. The client page
(`/aset/?id=`) fills the same card from `client_data`.
"""

from __future__ import annotations

from aktuari import config, lifetable_backtest, rank_hazard
from aktuari.site import outcomes, pages_rankbands
from aktuari.site.context import Context
from aktuari.site.fmt import esc, integer

ANCHOR = "coins-like-this"


def _bar(label: str, rate: float, top: float, mark: str = "", value: str = "") -> str:
    width = max(rate / top * 100, 0.6) if top else 0
    cls = f' class="{mark}"' if mark else ""
    value = value or pages_rankbands.pct(rate) + "%"
    return (
        f'<li{cls}><span class="like-label">{label}</span><span class="like-track" aria-hidden="true">'
        f'<i style="width:{width:.1f}%"></i></span><span class="like-value">{value}</span></li>'
    )


def refs(ctx: Context, table: dict, cell: dict, months: int) -> list[tuple[str, float, str]]:
    """The two reference rates, [(label, rate, printed value)]: the comparison band at the same age, and any rank
    ranked at least as long; a reference without a number is left out."""
    t, out = ctx.t, []
    other = len(table["rank_bands"]) - 1 if cell["band"] == 0 else 0
    by_key = {(r[0], r[1]): r for r in table["cells"]}
    row = by_key.get((other, cell["age"]))
    if row is not None and row[5] is not None:
        out.append((t("like.bar_band", ranks=pages_rankbands.rank_words(ctx, table, other)), row[5], ""))
    chance = ctx.life.ranks.chances.get(months + 1)
    if chance is not None:
        # printed as the rank section prints it (rankchart.chance_words), so the two match
        out.append((t("like.bar_age", months=integer(months)), chance[0], f"{chance[0] * 100:.0f}%"))
    return out


def reason(ctx: Context, asset_id: int) -> tuple[str, dict | None, int]:
    """(why there is no rate, or '' when there is one; the cell; months since the first ranking)."""
    life = ctx.life
    spell = life.spell(asset_id)
    if spell is None:
        return ctx.t("like.none_never", first=esc(life.doc["dates"][0])), None, 0
    facts = life.ranks.facts(asset_id)
    if spell["state"] != "now" or facts is None or not facts["ranked_now"]:
        last = f"#{integer(facts['last_rank'])}" if facts else ""
        return ctx.t("like.none_gone", month=esc(life.doc["dates"][-1]), rank=last, last=esc(spell["last"])), None, 0
    table = pages_rankbands.found(ctx)
    months = spell["months"] - 1
    cell = rank_hazard.lookup(table, facts["last_rank"], months) if table else None
    if cell is None:
        band = rank_hazard.band_index(facts["last_rank"], table["rank_bands"]) if table else 0
        age = rank_hazard.band_index(months, table["age_bands_months"]) if table else 0
        words = {"ranks": "", "ages": ""}
        if table:
            words = {
                "ranks": pages_rankbands.rank_words(ctx, table, band),
                "ages": pages_rankbands.age_words(ctx, table, age),
            }
        least = integer(config.get(ctx.cfg, "rank_hazard.min_assets"))
        return ctx.t("like.none_few", min=least, **words), None, months
    return "", cell, months


def first_sentence(ctx: Context, asset_id: int, months: int) -> str:
    """For an asset ranked in the first monthly ranking: its age is only known to be at least `months` (ADR 0049)."""
    spell = ctx.life.spell(asset_id)
    if not spell or not spell["before"]:
        return ""
    return ctx.t("like.first_ranking", first=esc(ctx.life.doc["dates"][0]), months=integer(months))


def card(ctx: Context, asset_id: int, name: str = "", year_line: str = "", compact: bool = False) -> str:
    """The card for one asset with a static page or the home hero (`name` = linked asset name for the title);
    empty without the life table. `compact` (the home hero, R7) leaves out the rank sentence and the bar note, which
    the asset page the title links to still carries, so the card fits the first screen."""
    if ctx.life is None:
        return ""
    t = ctx.t
    title = t("like.title_named", name=name) if name else t("like.title")
    why, cell, months = reason(ctx, int(asset_id))
    note = f'<p class="like-note">{t("like.note")}</p>'
    if cell is None:
        extra = f'<p class="like-year">{year_line}</p>' if year_line else ""
        return f"""<section class="like like-none" id="{ANCHOR}" aria-labelledby="{ANCHOR}-h">
  <h2 id="{ANCHOR}-h">{title}</h2>
  <p class="like-why">{why}</p>{extra}
  {note}
</section>"""
    table = pages_rankbands.found(ctx)
    window = integer(table["window_months"])
    others = refs(ctx, table, cell, months)
    top = max([cell["rate"], *(r[1] for r in others)])
    this = t(
        "like.bar_this",
        ranks=pages_rankbands.rank_words(ctx, table, cell["band"]),
        ages=pages_rankbands.age_words(ctx, table, cell["age"]),
    )
    bars = _bar(this, cell["rate"], top, "this") + "".join(_bar(label, rate, top, value=v) for label, rate, v in others)
    surv = pages_rankbands.survivorship_link(ctx)
    surv = f'<span class="like-surv">{surv}</span>' if surv else ""
    calib = "" if compact else lifetable_backtest.calibration_link(ctx)
    surv += f' <span class="like-calib">{calib}</span>' if calib else ""
    rank = ctx.life.ranks.facts(int(asset_id))["last_rank"]
    line = pages_rankbands.asset_line(ctx, rank, months)
    first = first_sentence(ctx, int(asset_id), months)
    first = f'\n  <p class="like-why like-first">{first}</p>' if first else ""
    dd = "" if compact else pages_rankbands.drawdown_line(ctx, int(asset_id), rank)
    dd = f'\n  <p class="rank-band like-dd">{dd}</p>' if dd else ""
    return f"""<section class="like" id="{ANCHOR}" aria-labelledby="{ANCHOR}-h">
  <h2 id="{ANCHOR}-h">{title}</h2>
  <p class="like-q"><span class="like-num">{pages_rankbands.pct(cell["rate"])}%</span>
  <span class="like-what">{t("like.what", window=window)}</span></p>
  <ul class="like-bars">{bars}</ul>{first}{"" if compact else outcomes.card_part(ctx, cell["band"], cell["age"])}
  {"" if compact else f'<p class="rank-band" data-isi="rank-band">{line}</p>'}{dd}
  <p class="like-note">{t("like.note")} {"" if compact else t("like.bars_note")} {surv}</p>
</section>"""


def home_card(ctx: Context) -> str:
    """The card for the home page's example asset (`home.example_id`), titled with its linked name; '' when that id
    is not in the catalogue."""
    from aktuari.site.pages_assets import any_asset_href  # pages_assets imports this module

    asset_id = ctx.cfg.get("home", {}).get("example_id")
    row = ctx.assets.by_id.get(asset_id) if ctx.assets is not None and asset_id else None
    if row is None:
        return ""
    return card(
        ctx,
        row["id"],
        name=f'<a href="{any_asset_href(ctx, row)}">{esc(row["name"] or row["symbol"])}</a>',
        compact=True,
    )


def client_shell(ctx: Context) -> str:
    """The empty card the client page fills (asset-client.js `likeCard`)."""
    if ctx.life is None:
        return ""
    t = ctx.t
    return f"""<section class="like" id="{ANCHOR}" aria-labelledby="{ANCHOR}-h" hidden>
  <h2 id="{ANCHOR}-h">{t("like.title")}</h2>
  <p class="like-q" data-isi="like-q" hidden><span class="like-num"></span> <span class="like-what"></span></p>
  <ul class="like-bars" data-isi="like-bars"></ul>
  <p class="like-why like-first" data-isi="like-first" hidden></p>
  <div class="like-outcomes" data-isi="like-outcomes" hidden><p class="out-q"></p>
  <span class="out-bar" aria-hidden="true"></span><ul class="out-key"></ul></div>
  <p class="like-why" data-isi="like-why"></p>
  <p class="like-year" data-isi="like-year" hidden></p>
  <p class="rank-band" data-isi="rank-band"></p>
  <p class="like-note">{t("like.note")} <span data-isi="like-bars-note" hidden>{t("like.bars_note")}</span>
  {pages_rankbands.survivorship_link(ctx)} {lifetable_backtest.calibration_link(ctx)}</p>
</section>"""


def client_data(ctx: Context) -> dict | None:
    """The raw sentences the client card needs; the numbers come from the `bands` and `rank` blocks."""
    if ctx.life is None:
        return None
    keys = ("what", "bar_this", "bar_band", "bar_age", "none_never", "none_gone", "first_ranking", "none_few")
    return {
        "start": ctx.life.doc["dates"][0],
        "latest": ctx.life.doc["dates"][-1],
        "min": config.get(ctx.cfg, "rank_hazard.min_assets"),
        "text": {k: ctx.t.raw(f"like.{k}") for k in keys},
    }
