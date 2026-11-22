"""Page bodies. Each function returns the HTML inside <main>; the layout is applied by aktuari.site.build."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from aktuari import config
from aktuari.site import chart
from aktuari.site.fmt import Text, esc, integer, markdown, months, percent, percent_range

# Page key -> path under the locale root. Paths follow the project plan, the same in every language.
PATHS = {"home": "", "method": "kaedah/", "receipts": "resit/"}
DATA_ANCHOR = "data"
# 60-second check: step key -> page it sends the reader to. Steps whose page is not built are left out.
CHECK_STEPS = (("check_headline", "home"), ("check_method", "method"), ("check_receipts", "receipts"))


@dataclass(frozen=True)
class Context:
    t: Text
    cfg: dict
    model: dict
    root: Path
    built: tuple[str, ...]

    @property
    def code(self) -> str:
        return self.t.code

    def href(self, page: str, code: str | None = None, anchor: str = "") -> str:
        code = code or self.code
        prefix = "" if code == config.get(self.cfg, "site.default_locale") else f"{code}/"
        return f"/{prefix}{PATHS[page]}" + (f"#{anchor}" if anchor else "")

    def num(self, text: str) -> str:
        """A published number: always a link to where it comes from (PRD H6)."""
        return f'<a class="num" href="{self.href("receipts", anchor=DATA_ANCHOR)}">{esc(text)}</a>'

    def content(self, name: str) -> str:
        return markdown((self.root / "kandungan" / self.code / f"{name}.md").read_text(encoding="utf-8"))


def home(ctx: Context) -> str:
    t, overall = ctx.t, ctx.model["overall"]
    lede = [t("home.lede", n=ctx.num(integer(overall["n"])), inactive=ctx.num(integer(overall["events"])))]
    median, lower, upper = overall["median"]
    if median is None:
        lede.append(t("home.lede_no_median", max=ctx.num(months(overall["max_months"]))))
    else:
        lede.append(
            t(
                "home.lede_median",
                median=ctx.num(months(median)),
                lower=ctx.num("–" if lower is None else months(lower)),
                upper=ctx.num("–" if upper is None else months(upper)),
            )
        )
    first = overall["horizons"][0] if overall["horizons"] else None
    if first:
        lede.append(t("home.lede_horizon", share=ctx.num(percent(first["survival"])), months=first["months"]))
    findings = config.get(ctx.cfg, "findings")
    steps = "".join(
        f'<li><a href="{ctx.href(page, anchor="headline" if page == "home" else "")}">{t("home." + key)}</a></li>'
        for key, page in CHECK_STEPS
        if page in ctx.built
    )
    return f"""
<section class="opening" id="headline" aria-labelledby="h-title">
  <h1 id="h-title">{t("home.title")}</h1>
  <p class="lede">{" ".join(lede)}</p>
</section>
{figure(ctx, overall, "overall")}
<div class="pair">
  <section aria-labelledby="h-findings">
    <h2 id="h-findings">{t("home.findings_title")}</h2>
    <p>{t("home.findings_pending", n=integer(findings["min_n_per_group"]), d=findings["min_diff_points_12m"])}</p>
  </section>
  <section aria-labelledby="h-check">
    <h2 id="h-check">{t("home.check_title")}</h2>
    <ol class="steps">{steps}</ol>
  </section>
</div>
"""


def figure(ctx: Context, curve: dict, chart_id: str) -> str:
    t = ctx.t
    labels = {
        "title": t("home.chart_title"),
        "desc": t("home.chart_desc"),
        "axis_x": t("home.axis_x"),
        "at": t("home.chart_at", s="{s}", m="{m}"),
        "median": t("home.chart_median", m="{m}"),
    }
    ticks = config.get(ctx.cfg, "site.chart_tick_months")
    svgs = "".join(chart.render(curve, kind, ticks[kind], labels, f"{chart_id}-{kind}") for kind in chart.SHAPES)
    data = json.dumps({"points": curve["points"], "readout": t.raw("home.readout")}, separators=(",", ":"))
    link = f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{t("home.table_link")}</a>'
    rows = "".join(
        f'<tr><th scope="row">{row["months"]}</th><td>{integer(row["at_risk"])}</td>'
        f"<td>{percent(row['survival'])}</td><td>{percent_range(row['lower'], row['upper'])}</td></tr>"
        for row in curve["table"]
    )
    return f"""
<figure class="plate" data-curve="{chart_id}">
  <figcaption>{t("home.chart_title")}</figcaption>
  <div class="plate-art">{svgs}</div>
  <p class="readout" aria-live="polite" data-hint="{t("home.readout_hint")}">{t("home.readout_hint")}</p>
  <script type="application/json" class="curve-data">{data.replace("</", "<\\/")}</script>
</figure>
<table class="life">
  <caption>{t("home.table_caption", link=link)}</caption>
  <thead><tr><th scope="col">{t("home.col_months")}</th><th scope="col">{t("home.col_at_risk")}</th>
  <th scope="col">{t("home.col_survival")}</th><th scope="col">{t("home.col_ci")}</th></tr></thead>
  <tbody>{rows}</tbody>
</table>
"""


def method(ctx: Context) -> str:
    t, cfg, counts = ctx.t, ctx.cfg, ctx.model["counts"]
    d = config.get(cfg, "definitions")
    code = lambda text: f"<code>{esc(text)}</code>"  # noqa: E731
    level = f"{d['confidence_level'] * 100:g}%"
    terms = [
        ("birth", {"field": code(d["birth_field"]), "fallback": code(d["birth_fallback_field"])}),
        ("event", {"status": code(d["death_status"]), "field": code(d["death_time_field"])}),
        ("censored", {}),
        ("excluded", {"statuses": ", ".join(code(s) for s in d["excluded_statuses"])}),
        ("cohort", {}),
        ("min_n", {"n": integer(d["min_n_per_curve"])}),
        ("horizons", {"list": ", ".join(str(m) for m in d["horizons_months"])}),
        ("ci", {"level": level}),
    ]
    defs = "".join(
        f"<div><dt>{t(f'method.{k}_term')}</dt><dd>{t(f'method.{k}_text', **v)}</dd></div>" for k, v in terms
    )
    rows = [(t("method.count_assets"), counts["assets"])]
    rows += [(t("method.count_status", status=code(s)), n) for s, n in counts["by_status"].items()]
    rows += [
        (t("method.count_excluded"), counts["excluded"]),
        (t("method.count_no_birth"), counts["no_birth"]),
        (t("method.count_used"), counts["used"]),
        (t("method.count_events"), ctx.model["overall"]["events"]),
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


PAGES = {"home": home, "method": method, "receipts": receipts}
