"""Page bodies. Each function returns the HTML inside <main>; the layout is applied by aktuari.site.build."""

from __future__ import annotations

from aktuari import config
from aktuari.catalogue import Assets
from aktuari.site import pages_assets, pages_cohorts, pages_fate, pages_groups
from aktuari.site.context import DATA_ANCHOR, PATHS, Context
from aktuari.site.fmt import Text, esc, integer

__all__ = ["DATA_ANCHOR", "PATHS", "Assets", "Context", "PAGES", "instances", "title"]

# 60-second check (PRD M4): step key -> page it sends the reader to. Steps whose page is not built are left out.
CHECK_STEPS = (
    ("check_headline", "home"),
    ("check_finding", "findings"),
    ("check_method", "method"),
    ("check_receipts", "receipts"),
)


def home(ctx: Context) -> str:
    t, share = ctx.t, ctx.model["share"]
    overall = share["overall"]
    lede = [t("home.lede", n=ctx.num(integer(overall["n"])), inactive=ctx.num(integer(overall["inactive"])))]
    if overall["share"] is not None:
        lede.append(t("home.lede_share", value=pages_cohorts.share_text(ctx, overall)))
    excluded = sum(share["excluded"].values())
    if excluded:
        lede.append(t("home.lede_excluded", n=ctx.num(integer(excluded))))
    steps = "".join(
        f'<li><a href="{ctx.href(page, anchor="headline" if page == "home" else "")}">{t("home." + key)}</a></li>'
        for key, page in CHECK_STEPS
        if page in ctx.built
    )
    finder = pages_assets.search_box(ctx) if ctx.assets is not None else ""
    method_link = f'<a href="{ctx.href("method")}">{t("home.method_link")}</a>'
    cohorts_link = f'<a href="{ctx.href("cohorts")}">{t("home.cohorts_link")}</a>'
    return f"""
<section class="opening" id="headline" aria-labelledby="h-title">
  <h1 id="h-title">{t("home.title")}</h1>
  <p class="lede">{" ".join(lede)}</p>
  <p class="aside">{t("home.no_end_date", date=esc(ctx.model["snapshot_at"][:10]), link=method_link)}</p>
  {finder}
</section>
{pages_cohorts.figure(ctx, "quarter", "overall")}
<p class="caption">{t("home.chart_caption", link=cohorts_link)}</p>
<div class="pair">
  <section aria-labelledby="h-findings">
    <h2 id="h-findings">{t("home.findings_title")}</h2>
    {pages_groups.finding_cards(ctx, config.get(ctx.cfg, "site.home_findings"))}
  </section>
  <section aria-labelledby="h-check">
    <h2 id="h-check">{t("home.check_title")}</h2>
    <ol class="steps">{steps}</ol>
  </section>
</div>
"""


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


def receipts(ctx: Context) -> str:
    t, model = ctx.t, ctx.model
    used = set(model["source"]["data_receipts"])
    if model["source"]["kind"] == "synthetic":
        data_note = t("receipts.data_synthetic")
    else:
        data_note = t("receipts.data_store", n=integer(len(used)))
    rows = "".join(_receipt_row(t, r, r.get("sha256") in used) for r in sorted(model["receipts"], key=_time))
    table = (
        f"""<div class="scroll" tabindex="0" role="region" aria-labelledby="r-calls"><table class="ledger calls">
  <thead><tr><th scope="col">{t("receipts.col_time")}</th><th scope="col">{t("receipts.col_endpoint")}</th>
  <th scope="col">{t("receipts.col_params")}</th><th scope="col">{t("receipts.col_http")}</th>
  <th scope="col">{t("receipts.col_credits")}</th><th scope="col">{t("receipts.col_mode")}</th>
  <th scope="col">{t("receipts.col_sha")}</th></tr></thead>
  <tbody>{rows}</tbody></table></div>"""
        if rows
        else f"<p>{t('receipts.empty')}</p>"
    )
    return f"""
<section class="opening" aria-labelledby="r-title">
  <h1 id="r-title">{t("receipts.title")}</h1>
  <p class="lede">{t("receipts.lede")}</p>
</section>
<section id="{DATA_ANCHOR}" aria-labelledby="r-data">
  <h2 id="r-data">{t("receipts.data_title")}</h2>
  <p>{data_note}</p>
</section>
<section aria-labelledby="r-calls">
  <h2 id="r-calls">{t("receipts.calls_title")}</h2>
  {table}
</section>
"""


def _time(receipt: dict) -> str:
    return receipt.get("fetched_at") or ""


def _receipt_row(t: Text, r: dict, used: bool) -> str:
    params = "<br>".join(f"<code>{esc(k)}={esc(v)}</code>" for k, v in sorted((r.get("params") or {}).items()))
    sha = r.get("sha256") or ""
    mode = t("receipts.mode_keyless") if r.get("mode") == "keyless" else t("receipts.mode_keyed")
    credits = "–" if r.get("credit_count") is None else integer(r["credit_count"])
    mark = f' <span class="used">{t("receipts.used")}</span>' if used else ""
    status = r.get("http_status")
    state = "ok" if status == 200 else "refused"
    cells = [
        ("time", "time", esc(_time(r)[:19].replace("T", " "))),
        ("endpoint", "endpoint", f"<code>{esc(r.get('endpoint', ''))}</code>"),
        ("params", "params", params),
        ("http", f"http {state}", f'<span class="dot" aria-hidden="true"></span>{esc(status)}'),
        ("credits", "credits", credits),
        ("mode", "mode", mode),
        ("sha", "sha", f'<code title="{esc(sha)}">{esc(sha[:12])}</code>{mark}'),
    ]
    tds = "".join(
        f'<td class="{cls}" data-label="{t("receipts.col_" + key)}"><span>{body}</span></td>'
        for key, cls, body in cells
    )
    return f'<tr id="r-{esc(sha[:12])}">{tds}</tr>'


PAGES = {
    "home": home,
    "search": pages_assets.search,
    "asset": pages_assets.asset,
    "cohorts": pages_cohorts.cohorts,
    "cohort": pages_cohorts.cohort,
    "fate": pages_fate.fate,
    "findings": pages_groups.findings,
    "finding": pages_groups.finding,
    "method": method,
    "receipts": receipts,
    "feedback": pages_fate.feedback,
}
TITLES = {
    "cohort": pages_cohorts.cohort_title,
    "finding": pages_groups.finding_title,
    "asset": pages_assets.asset_title,
}


def instances(document: dict, assets: Assets | None = None) -> list[tuple[str, str]]:
    """Every (page, slug) the model calls for: one page per share group and per finding, one per asset in the catalogue
    (when there is one), one of each other page."""
    out = []
    for page, path in PATHS.items():
        if page == "asset":
            out += [(page, str(row["id"])) for row in (assets.rows if assets else [])]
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
