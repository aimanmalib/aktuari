"""Page bodies. Each function returns the HTML inside <main>; the layout is applied by aktuari.site.build."""

from __future__ import annotations

from aktuari import config
from aktuari.catalogue import Assets
from aktuari.site import pages_assets, pages_cohorts, pages_fate, pages_groups, pages_home, pages_receipts
from aktuari.site.context import DATA_ANCHOR, PATHS, Context
from aktuari.site.fmt import esc, integer

__all__ = ["DATA_ANCHOR", "PATHS", "Assets", "Context", "PAGES", "instances", "title"]


def method(ctx: Context) -> str:
    t, cfg, counts, share = ctx.t, ctx.cfg, ctx.model["counts"], ctx.model["share"]
    code = lambda text: f"<code>{esc(text)}</code>"  # noqa: E731
    level = f"{share['confidence'] * 100:g}%"
    terms = [
        ("birth", {"field": code(share["birth_field"])}),
        ("event", {"status": code(config.get(cfg, "share.inactive_status"))}),
        ("no_end", {}),
        ("excluded", {"statuses": ", ".join(code(s) for s in share["excluded"])}),
        ("cohort", {}),
        ("min_n", {"n": integer(share["min_n"])}),
        ("ci", {"level": level}),
        ("census", {"field": code(ctx.model["census"]["year_field"])}),
        ("era", pages_cohorts.era(ctx)),
    ]
    defs = "".join(
        f"<div><dt>{t(f'method.{k}_term')}</dt><dd>{t(f'method.{k}_text', **v)}</dd></div>" for k, v in terms
    )
    rows = [(t("method.count_assets"), counts["assets"])]
    rows += [(t("method.count_status", status=code(s)), n) for s, n in counts["by_status"].items()]
    rows += [
        (t("method.count_excluded"), sum(share["excluded"].values())),
        (t("method.count_no_birth"), sum(share["no_birth"].values())),
        (t("method.count_used"), share["overall"]["n"]),
        (t("method.count_events"), share["overall"]["inactive"]),
    ]
    count_rows = "".join(f'<tr><th scope="row">{label}</th><td>{ctx.num(integer(n))}</td></tr>' for label, n in rows)
    return f"""
<section class="opening" aria-labelledby="m-title">
  <h1 id="m-title">{t("method.title")}</h1>
  <p class="lede">{t("method.lede")}</p>
</section>
<section aria-labelledby="m-defs">
  <h2 id="m-defs">{t("method.defs_title")}</h2>
  <dl class="defs">{defs}</dl>
</section>
<section class="prose">{ctx.content("method")}</section>
<section aria-labelledby="m-counts">
  <h2 id="m-counts">{t("method.counts_title")}</h2>
  <table class="ledger">
    <tbody>{count_rows}
    <tr><th scope="row">{t("method.snapshot")}</th><td>{esc(ctx.model["snapshot_at"])}</td></tr></tbody>
  </table>
</section>
"""


PAGES = {
    "home": pages_home.home,
    "search": pages_assets.search,
    "asset": pages_assets.asset,
    "cohorts": pages_cohorts.cohorts,
    "cohort": pages_cohorts.cohort,
    "fate": pages_fate.fate,
    "findings": pages_groups.findings,
    "finding": pages_groups.finding,
    "method": method,
    "receipts": pages_receipts.receipts,
    "feedback": pages_fate.feedback,
}
TITLES = {
    "cohort": pages_cohorts.cohort_title,
    "finding": pages_groups.finding_title,
    "asset": pages_assets.asset_title,
}


def instances(document: dict, assets: Assets | None = None) -> list[tuple[str, str]]:
    """Every (page, slug) the model calls for: one page per share group and per finding, one per catalogue asset whose
    status gets a page (when there is a catalogue), one of each other page."""
    out = []
    for page, path in PATHS.items():
        if page == "asset":
            out += [(page, str(row["id"])) for row in (assets.paged() if assets else [])]
        elif page == "cohort":
            out += [(page, slug) for slug in pages_cohorts.instances(document)]
        elif page == "finding":
            out += [(page, f["id"]) for f in document["findings"]]
        elif "{slug}" not in path:
            out.append((page, ""))
    return out


def title(ctx: Context) -> str:
    return (
        TITLES[ctx.page](ctx)
        if ctx.page in TITLES
        else ctx.t("home.title" if ctx.page == "home" else f"{ctx.page}.title")
    )
