"""The receipts page (PRD K12): a summary of the calls by endpoint, then the calls, folded by endpoint so a full
fetch of several hundred calls does not make the page tens of thousands of pixels long (ADR 0015). Each endpoint
shows its newest `receipts.rows_per_endpoint` calls plus any call another page links to; every call is in the
receipts CSV (ADR 0026)."""

from __future__ import annotations

from collections import Counter

from aktuari import config
from aktuari.site.context import DATA_ANCHOR, DOWNLOADS, RANKINGS_ANCHOR, Context, list_id
from aktuari.site.downloads import RANKINGS_CSV, RECEIPTS_CSV
from aktuari.site.fmt import Text, esc, integer

SUMMARY_COLUMNS = ("calls", "credits", "http", "used", "span")


def receipts(ctx: Context) -> str:
    t, model = ctx.t, ctx.model
    used = set(model["source"]["data_receipts"])
    if model["source"]["kind"] == "synthetic":
        data_note, data_list = t("receipts.data_synthetic"), ""
    else:
        data_note, data_list = t("receipts.data_store", n=integer(len(used))), sources(ctx, every=True)
    groups = by_endpoint(model["receipts"])
    body = f"<p>{t('receipts.empty')}</p>"
    if groups:
        open_up_to = config.get(ctx.cfg, "receipts.open_up_to")
        newest = config.get(ctx.cfg, "receipts.rows_per_endpoint")
        pinned = linked_receipts(model)
        lists = "".join(
            _calls(t, endpoint, calls, shown, used, len(shown) <= open_up_to)
            for endpoint, calls in groups
            for shown in [shown_calls(calls, newest, pinned)]
        )
        csv_link = f'<a href="/{DOWNLOADS}{RECEIPTS_CSV}" download>{RECEIPTS_CSV}</a>'
        body = _summary(t, groups, used) + f"<p>{t('receipts.csv_note', n=integer(newest), link=csv_link)}</p>" + lists
    return f"""
<section class="opening" aria-labelledby="r-title">
  <h1 id="r-title">{t("receipts.title")}</h1>
  <p class="lede">{t("receipts.lede")}</p>
</section>
<section id="{DATA_ANCHOR}" aria-labelledby="r-data">
  <h2 id="r-data">{t("receipts.data_title")}</h2>
  <p>{data_note}</p>
  {data_list}
</section>
{rankings(ctx)}
<section aria-labelledby="r-calls">
  <h2 id="r-calls">{t("receipts.calls_title")}</h2>
  {body}
</section>
"""


RANKING_COLUMNS = ("date", "start", "limit", "http", "credits", "sha")


def rankings(ctx: Context) -> str:
    """The calls the life table was read from (ADR 0031): a count and credit total read from their receipts, every
    call in one folded compact table, and the CSV. Life-table numbers link here (PRD H6). Empty without a life table."""
    if ctx.life is None:
        return ""
    t, source = ctx.t, ctx.life.doc["source"]
    calls = sorted(source.get("calls", []), key=_page)
    title = t("receipts.rankings_title", n=integer(len(calls)), credits=integer(_credits(calls)))
    if not calls:
        body = f"<p>{t('receipts.rankings_none')}</p>"
    else:
        limit = esc(config.get(ctx.cfg, "api.rankings.limit"))
        csv_link = f'<a href="/{DOWNLOADS}{RANKINGS_CSV}" download>{RANKINGS_CSV}</a>'
        note = t(
            "receipts.rankings_note",
            endpoint=f"<code>{esc(source['endpoint'])}</code>",
            limit=f"<code>limit={limit}</code>",
            first=esc(_date(calls[0])),
            last=esc(_date(calls[-1])),
            link=csv_link,
        )
        heads = "".join(f'<th scope="col">{t("receipts.rank_col_" + k)}</th>' for k in RANKING_COLUMNS)
        rows = "".join(_ranking_row(c) for c in calls)
        label = t("receipts.list_label", n=integer(len(calls)))
        body = f"""<p>{note}</p>
<details class="call-list" id="rankings-calls">
  <summary><code>{esc(source["endpoint"])}</code> <span class="muted">{label}</span></summary>
  <div class="scroll" tabindex="0" role="region" aria-labelledby="r-rankings"><table class="ledger rank-calls">
  <thead><tr>{heads}</tr></thead>
  <tbody>{rows}</tbody></table></div>
</details>"""
    return f"""<section id="{RANKINGS_ANCHOR}" aria-labelledby="r-rankings">
  <h2 id="r-rankings">{title}</h2>
  {body}
</section>"""


def _date(call: dict) -> str:
    return str((call.get("params") or {}).get("date", ""))


def _page(call: dict) -> tuple[str, int]:
    return _date(call), int((call.get("params") or {}).get("start", 1))


def _ranking_row(call: dict) -> str:
    params, sha = call.get("params") or {}, call.get("sha256") or ""
    status = call.get("http_status")
    credits = "–" if call.get("credit_count") is None else integer(call["credit_count"])
    cells = (
        esc(_date(call)),
        esc(params.get("start", 1)),
        esc(params.get("limit", "")),
        f'<span class="dot" aria-hidden="true"></span>{esc(status)}',
        credits,
        f'<code title="{esc(sha)}">{esc(sha[:12])}</code>',
    )
    state = "ok" if status == 200 else "refused"
    classes = ("date", "", "", f"http {state}", "", "sha")
    tds = "".join(f'<td class="{c}">{v}</td>' if c else f"<td>{v}</td>" for c, v in zip(classes, cells, strict=True))
    return f'<tr id="k-{esc(sha[:12])}">{tds}</tr>'


def by_endpoint(receipts: list[dict]) -> list[tuple[str, list[dict]]]:
    """Calls grouped by endpoint, each group in time order, groups in the order of their first call."""
    groups: dict[str, list[dict]] = {}
    for r in sorted(receipts, key=_time):
        groups.setdefault(r.get("endpoint") or "", []).append(r)
    return list(groups.items())


def linked_receipts(model: dict) -> set[str]:
    """The 12-character receipt ids other pages link to (`/resit/#r-<id>`): the snapshot behind each fate row."""
    fate = model.get("fate") or {}
    return {row["receipt"][:12] for row in fate.get("rows", []) if row.get("receipt")}


def shown_calls(calls: list[dict], newest: int, pinned: set[str]) -> list[dict]:
    """The calls of one endpoint the page lists, in time order: the newest `newest`, plus every pinned one."""
    cut = len(calls) - newest
    return [r for i, r in enumerate(calls) if i >= cut or (r.get("sha256") or "")[:12] in pinned]


def used_by_endpoint(model: dict, endpoints: set[str] | None = None) -> list[tuple[str, list[dict]]]:
    """The calls the published numbers were computed from (`source.data_receipts`), grouped like `by_endpoint`;
    only `endpoints` when given."""
    used = set(model["source"]["data_receipts"])
    kept = [r for r in model["receipts"] if r.get("sha256") in used]
    return by_endpoint([r for r in kept if endpoints is None or r.get("endpoint") in endpoints])


def share_endpoints(ctx: Context) -> set[str]:
    """The shares and findings come from the catalogue (`map`: status, chain) and `info` (date added, tags)."""
    return {config.get(ctx.cfg, "api.map.path"), config.get(ctx.cfg, "api.info.path")}


def sources(ctx: Context, every: bool = False) -> str:
    """One line per endpoint the share numbers came from (with `every`, each endpoint behind any published number),
    each a link to that endpoint's calls on the receipts page."""
    items = []
    chosen = None if every else share_endpoints(ctx)
    for endpoint, calls in used_by_endpoint(ctx.model, chosen):
        key = "receipts.source_one" if len(calls) == 1 else "receipts.source"
        text = ctx.t(
            key, endpoint=f"<code>{esc(endpoint)}</code>", n=integer(len(calls)), span=_span(calls[0], calls[-1])
        )
        items.append(f'<li><a href="{ctx.href("receipts", anchor=list_id(endpoint))}">{text}</a></li>')
    if not items:  # a sample build: no response behind the numbers, said so with the same link
        return f'<a href="{ctx.href("receipts", anchor=DATA_ANCHOR)}">{ctx.t("receipts.source_synthetic")}</a>'
    return f'<ul class="sources">{"".join(items)}</ul>'


def _time(receipt: dict) -> str:
    return receipt.get("fetched_at") or ""


def _minute(receipt: dict) -> str:
    return esc(_time(receipt)[:16].replace("T", " "))


def _span(first: dict, last: dict) -> str:
    """'2026-11-23 09:30–09:43' within one day, both full times across days."""
    start, end = _minute(first), _minute(last)
    if start == end:
        return start
    return f"{start}–{end[11:]}" if start[:10] == end[:10] else f"{start} – {end}"


def _credits(calls: list[dict]) -> int:
    return sum(r.get("credit_count") or 0 for r in calls)


def _statuses(calls: list[dict]) -> str:
    counts = Counter(r.get("http_status") for r in calls)
    return " · ".join(f"{esc(status)} ×{integer(n)}" for status, n in sorted(counts.items(), key=lambda i: str(i[0])))


def _summary(t: Text, groups: list[tuple[str, list[dict]]], used: set) -> str:
    rows = []
    for endpoint, calls in groups:
        cells = [
            ("calls", integer(len(calls))),
            ("credits", integer(_credits(calls))),
            ("http", _statuses(calls)),
            ("used", integer(sum(r.get("sha256") in used for r in calls))),
            ("span", _span(calls[0], calls[-1])),
        ]
        tds = "".join(f'<td class="s-{k}" data-label="{t("receipts.col_" + k)}">{v}</td>' for k, v in cells)
        head = f'<a href="#{list_id(endpoint)}"><code>{esc(endpoint)}</code></a>'
        rows.append(f'<tr><th scope="row">{head}</th>{tds}</tr>')
    every = [r for _, calls in groups for r in calls]
    heads = "".join(f'<th scope="col">{t("receipts.col_" + k)}</th>' for k in SUMMARY_COLUMNS)
    total = t("receipts.summary_total", n=integer(len(every)), credits=integer(_credits(every)))
    return f"""<p>{total}</p>
<div class="scroll" tabindex="0" role="region" aria-labelledby="r-calls"><table class="ledger endpoints">
  <thead><tr><th scope="col">{t("receipts.col_endpoint")}</th>{heads}</tr></thead>
  <tbody>{"".join(rows)}</tbody></table></div>"""


def _calls(t: Text, endpoint: str, calls: list[dict], shown: list[dict], used: set, opened: bool) -> str:
    rows = "".join(_receipt_row(t, r, r.get("sha256") in used) for r in shown)
    if len(shown) < len(calls):
        label = t("receipts.list_label_some", shown=integer(len(shown)), n=integer(len(calls)))
    elif len(calls) == 1:
        label = t("receipts.list_label_one")
    else:
        label = t("receipts.list_label", n=integer(len(calls)))
    return f"""<details class="call-list" id="{list_id(endpoint)}"{" open" if opened else ""}>
  <summary><code>{esc(endpoint)}</code> <span class="muted">{label}</span></summary>
  <div class="scroll" tabindex="0" role="region" aria-label="{esc(endpoint)}"><table class="ledger calls">
  <thead><tr><th scope="col">{t("receipts.col_time")}</th><th scope="col">{t("receipts.col_endpoint")}</th>
  <th scope="col">{t("receipts.col_params")}</th><th scope="col">{t("receipts.col_http")}</th>
  <th scope="col">{t("receipts.col_credits")}</th><th scope="col">{t("receipts.col_mode")}</th>
  <th scope="col">{t("receipts.col_sha")}</th></tr></thead>
  <tbody>{rows}</tbody></table></div>
</details>"""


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
