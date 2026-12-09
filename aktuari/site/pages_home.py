"""The home page: the opening with the product in a phone and a browser frame, the field of squares, the quarter
chart, the latest snapshot, findings, the 60-second check, questions and the demo. Every string is in locales/;
every list and path (questions, demo commands, frame pages, video) is in config/aktuari.json `site`."""

from __future__ import annotations

import hashlib
import struct
from pathlib import Path

from aktuari import config
from aktuari.site import likethis, pages_assets, pages_cohorts, pages_groups, pages_lifetable
from aktuari.site.context import Context
from aktuari.site.fmt import esc, integer

STATIC = Path(__file__).resolve().parent / "static"
SUMMARY = "summary.json"
THEMES = ("light", "dark")
CENSUS_CELLS = 100
# 60-second check (PRD M4): step key -> page it sends the reader to. Steps whose page is not built are left out.
CHECK_STEPS = (
    ("check_headline", "home"),
    ("check_finding", "findings"),
    ("check_method", "method"),
    ("check_receipts", "receipts"),
    ("check_live", "asset"),
)


def webp_size(path: Path) -> tuple[int, int]:
    """Width and height from a WebP header (lossy, lossless or extended), so every frame image has fixed dimensions."""
    head = path.read_bytes()[:30]
    if head[:4] != b"RIFF" or head[8:12] != b"WEBP":
        raise ValueError(f"{path.name} is not a WebP file")
    kind = head[12:16]
    if kind == b"VP8 ":
        width, height = struct.unpack("<HH", head[26:30])
        return width & 0x3FFF, height & 0x3FFF
    if kind == b"VP8L":
        bits = int.from_bytes(head[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if kind == b"VP8X":
        return int.from_bytes(head[24:27], "little") + 1, int.from_bytes(head[27:30], "little") + 1
    raise ValueError(f"{path.name}: unknown WebP chunk {kind!r}")


def _shots(ctx: Context, frame: str) -> str:
    """The light and dark screenshot of one frame; CSS shows the one that matches the theme. The dark one is lazy, so
    a light page never fetches it."""
    folder = config.get(ctx.cfg, "site.shots.dir")
    alt = ctx.t(f"home.shot_{frame}_alt")
    out = []
    for theme in THEMES:
        path = STATIC.parent / folder / f"{frame}-{theme}.webp"
        width, height = webp_size(path)
        version = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        lazy = ' loading="lazy"' if theme == "dark" else ""
        out.append(
            f'<img class="shot shot-{theme}" src="/{folder}/{path.name}?v={version}" width="{width}" '
            f'height="{height}" alt="{alt}" decoding="async"{lazy}>'
        )
    return "".join(out)


def stage(ctx: Context) -> str:
    host = config.get(ctx.cfg, "site.url").split("://", 1)[-1].rstrip("/")
    address = esc(host + config.get(ctx.cfg, "site.shots.browser.path"))
    return f"""<div class="stage" role="group" aria-label="{ctx.t("home.stage_label")}">
    <figure class="browser"><div class="bar" aria-hidden="true"><i></i><i></i><i></i><span>{address}</span></div>
      {_shots(ctx, "browser")}</figure>
    <figure class="phone">{_shots(ctx, "phone")}</figure>
  </div>"""


def census_cells(by_status: dict[str, int], order: tuple[str, ...]) -> list[str]:
    """CENSUS_CELLS squares split between the statuses by largest remainder, so they always add up to CENSUS_CELLS."""
    total = sum(by_status[s] for s in order) or 1
    exact = {s: by_status[s] * CENSUS_CELLS / total for s in order}
    cells = {s: int(exact[s]) for s in order}
    for s in sorted(order, key=lambda s: exact[s] - cells[s], reverse=True)[: CENSUS_CELLS - sum(cells.values())]:
        cells[s] += 1
    return [s for s in order for _ in range(cells[s])]


def census(ctx: Context) -> str:
    """Every listed asset as CENSUS_CELLS squares in status order (active, inactive, untracked); the active and
    inactive squares fill in once, the untracked ones stay pale."""
    t, overall = ctx.t, ctx.model["census"]["overall"]
    marks = {"active": ' class="a"', "inactive": ' class="x"', "untracked": ""}
    cells = census_cells(overall["by_status"], tuple(marks))
    field = "".join(f'<i{marks[s]} style="--i:{i}"></i>' if marks[s] else "<i></i>" for i, s in enumerate(cells))
    keys = "".join(f'<span class="key"><i{marks[s]}></i>{t("home.census_" + s)}</span>' for s in marks)
    return f"""<figure class="census" aria-label="{t("home.census_label")}">
  <div class="census-field" aria-hidden="true">{field}</div>
  <figcaption>{keys}
  <span>{t("home.census_unit", n=ctx.census_num(integer(overall["n"])))}</span></figcaption>
</figure>"""


def life_leads(ctx: Context) -> bool:
    """The life table takes the H1 when it is on and its median time ranked can be estimated (ADR 0031)."""
    return ctx.life is not None and ctx.life.doc["all"]["median"] is not None and ctx.life.headline() is not None


def headline(ctx: Context, linked: bool = True) -> str:
    """The H1: the life table's headline when it leads, otherwise how many of the listed assets are active today,
    from the census. Linked numbers in the page, plain ones in the document title."""
    if life_leads(ctx):
        return pages_lifetable.headline(ctx, linked)
    return census_headline(ctx, linked)


def census_headline(ctx: Context, linked: bool = True) -> str:
    whole, num = ctx.model["census"]["overall"], (ctx.num if linked else esc)
    active = num(integer(whole["by_status"].get("active", 0)))
    return ctx.t("home.title", active=active, total=num(integer(whole["n"])))


def proof_href(ctx: Context) -> str:
    """The live CoinMarketCap call on the proof asset's page, or '' when that page is not built."""
    proof_id = config.get(ctx.cfg, "site.live_proof_asset")
    if ctx.assets is None or not any(r["id"] == proof_id for r in ctx.assets.paged()):
        return ""
    return f"{pages_assets.asset_href(ctx, proof_id)}#a-proof"


def opening(ctx: Context) -> str:
    t, whole = ctx.t, ctx.model["census"]["overall"]
    counts = {s: ctx.census_num(integer(v)) for s, v in whole["by_status"].items()}
    rest = whole["n"] - whole["by_status"].get("active", 0)
    lede = [t("home.lede", rest=ctx.census_num(integer(rest)), **counts)]
    if life_leads(ctx):
        lede.insert(0, t("home.lede_census", census=census_headline(ctx)))
    if whole["share"] is not None:
        lede.append(t("home.lede_active", value=pages_cohorts.share_text(ctx, whole)))
    finder, a = "", pages_assets
    if ctx.assets is not None:  # the search, its examples and the example asset's card (ADR 0041)
        many = f'<p class="pf-link"><a href="{ctx.href("portfolio")}">{t("home.portfolio_link")}</a></p>'
        many = many if "portfolio" in ctx.built else ""  # the list check (ADR 0048)
        finder = a.search_box(ctx, label=t("home.question")) + a.examples(ctx) + many + likethis.home_card(ctx)
    method_link = f'<a href="{ctx.href("method")}">{t("home.method_link")}</a>'
    glossary_link = f'<a href="{ctx.href("method", anchor="m-words")}">{t("home.glossary_link")}</a>'
    return f"""
<section class="hero" id="headline" aria-labelledby="h-title">
  <h1 id="h-title">{headline(ctx)}</h1>
  <div class="hero-text">
    {finder}
    <p class="tagline">{esc(config.get(ctx.cfg, "site.tagline")[ctx.code])}</p>
    <p class="lede">{" ".join(lede)}</p>
    <p class="actions"><a class="button" href="{ctx.href("search")}">{t("home.action_search")}</a>
    <a class="button second" href="{ctx.href("method")}">{t("home.action_method")}</a></p>
    <p class="aside">{t("home.no_end_date", date=esc(ctx.model["snapshot_at"][:10]), link=method_link)}
    {t("home.glossary_line", link=glossary_link)}</p>
  </div>
  {stage(ctx)}
</section>
{census(ctx)}"""


def live(ctx: Context) -> str:
    """The snapshot counts as built, re-read from the latest build's summary.json (data-hidup) in case this page is
    an older cached copy. States: muat / ada / kosong / ralat; ?keadaan= forces one."""
    t, counts = ctx.t, ctx.model["counts"]["by_status"]
    snapshot = esc(ctx.model["snapshot_at"][:16].replace("T", " ")) + " UTC"
    rows = [("live_snapshot", "snapshot", f'<time data-medan="snapshot">{snapshot}</time>')]
    for status in ("active", "inactive", "untracked"):
        number = ctx.census_num(integer(counts.get(status, 0))).replace("<a ", f'<a data-medan="counts.{status}" ', 1)
        rows.append((f"live_{status}", status, number))
    tally = "".join(f'<div class="t-{c}"><dt>{t("home." + k)}</dt><dd>{v}</dd></div>' for k, c, v in rows)
    href = proof_href(ctx)
    proof = f'<a href="{href}">{t("home.live_proof")}</a>' if href else ""
    time = esc(config.get(ctx.cfg, "refresh.daily_time_local"))
    return f"""
<section class="band live" aria-labelledby="h-live" data-hidup="/data/{SUMMARY}">
  <div class="split">
    <div>
      <h2 id="h-live">{t("home.live_title")}</h2>
      <p class="intro">{t("home.live_intro", time=time)}</p>
      <p class="live-state" role="status"><span data-keadaan="muat">{t("home.live_loading")}</span>
      <span data-keadaan="ada">{t("home.live_ok")}</span><span data-keadaan="kosong">{t("home.live_empty")}</span>
      <span data-keadaan="ralat">{t("home.live_error")}</span></p>
      <p class="links"><a href="{ctx.href("receipts")}">{t("home.live_receipts")}</a>{proof}</p>
    </div>
    <dl class="tally">{tally}</dl>
  </div>
</section>"""


def _step_href(ctx: Context, page: str) -> str:
    if page == "asset":
        return proof_href(ctx)
    if page not in ctx.built:
        return ""
    return ctx.href(page, anchor="headline" if page == "home" else "")


EXTERNAL_MARK = (
    '<svg class="ext" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">'
    '<path d="M6 3H3v10h10v-3M9 3h4v4M13 3 7 9" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>'
)


def video_step(ctx: Context) -> str:
    """First step of the check: the demo video from config `demo_video`; no url, no step."""
    demo = ctx.cfg.get("demo_video") or {}
    url, seconds = demo.get("url") or "", demo.get("seconds") or 0
    if not url or not seconds:
        return ""
    words = ctx.t("home.check_video", seconds=integer(seconds))
    return f'<li id="demo-video">{_away(url, words, ctx.t("home.check_video_new_tab"))}</li>'


def _away(url: str, txt: str, note: str) -> str:
    """A link that leaves the site: the drawn EXTERNAL_MARK, and where it opens for screen readers only."""
    return f'<a href="{esc(url)}" target="_blank" rel="noopener">{txt}{EXTERNAL_MARK}<span class="vh">{note}</span></a>'


def judge_links(ctx: Context) -> str:
    """The deck, how it is built and how to run the tests, from config `site.for_judges` (ADR 0053)."""
    items = [i for i in ctx.cfg["site"].get("for_judges") or [] if str(i.get("url", "")).startswith("https://")]
    links = "".join(_away(i["url"], ctx.t("home." + i["key"]), ctx.t("home.judges_new_tab")) for i in items)
    return f'<p class="links judges">{links}</p>' if links else ""


def check(ctx: Context) -> str:
    t = ctx.t
    links = [(key, href) for key, page in CHECK_STEPS if (href := _step_href(ctx, page))]
    video = video_step(ctx)
    steps = video + "".join(f'<li><a href="{href}">{t("home." + key)}</a></li>' for key, href in links)
    count = len(links) + bool(video)
    return f"""
<section class="band" id="for-judges" aria-labelledby="h-check">
  <div class="split">
    <div><h2 id="h-check">{t("home.check_title")}</h2><p class="intro">{t("home.check_intro", n=count)}</p>
    {judge_links(ctx)}</div>
    <ol class="path">{steps}</ol>
  </div>
</section>"""


def faq(ctx: Context) -> str:
    t, cfg = ctx.t, ctx.cfg
    values = {
        "batch": integer(config.get(cfg, "api.info.batch_size")),
        "min_n": integer(config.get(cfg, "findings.min_n_per_group")),
        "points": config.get(cfg, "findings.min_diff_points"),
        "level": f"{config.get(cfg, 'definitions.confidence_level') * 100:g}%",
        "group_n": integer(config.get(cfg, "share.min_n_per_group")),
        "time": esc(config.get(cfg, "refresh.daily_time_local")),
    }
    life = "_life" if ctx.life is not None else ""
    items = "".join(
        f"<details><summary>{t(f'home.faq.q_{k}')}</summary>"
        f"<p>{t(f'home.faq.a_{k}' + (life if k == 'share' else ''), **values)}</p></details>"
        for k in config.get(cfg, "site.faq")
    )
    return f"""
<section class="band" aria-labelledby="h-faq">
  <div class="split">
    <h2 id="h-faq">{t("home.faq_title")}</h2>
    <div class="faq">{items}</div>
  </div>
</section>"""


def demo(ctx: Context) -> str:
    t = ctx.t
    commands = "\n".join(esc(c) for c in config.get(ctx.cfg, "site.demo_commands"))
    url = config.get(ctx.cfg, "site.video_url")
    video = (
        f'<video class="video" controls preload="none" src="{esc(url)}" aria-label="{t("home.demo_video")}"></video>'
        if url
        else ""
    )
    return f"""
<section class="band" aria-labelledby="h-demo">
  <div class="split">
    <div><h2 id="h-demo">{t("home.demo_title")}</h2><p class="intro">{t("home.demo_text")}</p></div>
    <div><pre class="commands"><code>{commands}</code></pre>{video}</div>
  </div>
</section>"""


def census_run(ctx: Context) -> tuple[int, int] | None:
    """The longest run of consecutive years added (each with a share, the snapshot's year left out) whose share active
    is under `site.home_census_below`, as (first, last); None when no year qualifies."""
    below = config.get(ctx.cfg, "site.home_census_below")
    current = int(ctx.model["snapshot_at"][:4])
    best, run = None, []
    for row in ctx.model["census"]["years"]:
        if row["share"] is not None and row["year"] != current and row["share"] < below:
            run = run + [row["year"]] if run and run[-1] == row["year"] - 1 else [row["year"]]
            if best is None or len(run) > best[1] - best[0] + 1:
                best = (run[0], run[-1])
        elif row["share"] is not None:
            run = []
    return best


def census_title(ctx: Context) -> str:
    run = census_run(ctx)
    if run is None:
        return ctx.t("home.census_chart_title")
    share = f"{config.get(ctx.cfg, 'site.home_census_below') * 100:g}%"
    return ctx.t("home.census_run_title", first=ctx.num(str(run[0])), last=ctx.num(str(run[1])), share=share)


def findings_title(ctx: Context) -> str:
    life = pages_groups.life_findings(ctx)
    if life:
        return pages_groups.life_title(ctx, life[0])
    found = ctx.model["year_findings"]["findings"]
    return pages_groups.year_title(ctx, found[0]) if found else ctx.t("home.findings_title")


def symbols_band(ctx: Context) -> str:
    """One sentence on shared symbols (ADR 0029), linked to the symbols page."""
    t, section = ctx.t, ctx.model["symbols"]
    top = section["top"][0] if section["top"] else None
    spot = next((r for r in section["spotlight"] if r["n"]), section["top"][1] if len(section["top"]) > 1 else None)
    text = ""
    if spot and top:
        link = f'<a href="{ctx.href("symbols")}">{t("home.symbols_link")}</a>'
        text = t(
            "home.symbols_text",
            active=ctx.num(integer(spot["active"])),
            symbol=f'<span class="sym">{esc(spot["symbol"])}</span>',
            top=f'<span class="sym">{esc(top["symbol"])}</span>',
            top_n=ctx.num(integer(top["n"])),
            link=link,
        )
    title = t(
        "home.symbols_title",
        sharing=ctx.num(integer(section["assets_sharing"])),
        total=ctx.num(integer(section["assets"])),
    )
    return f"""
<section class="band" aria-labelledby="h-symbols">
  <div class="split">
    <h2 id="h-symbols">{title}</h2>
    <p class="intro">{text}</p>
  </div>
</section>"""


def life_band(ctx: Context) -> str:
    """The life table chart under the census, linked to its page (ADR 0031)."""
    if ctx.life is None:
        return ""
    t = ctx.t
    link = f'<a href="{ctx.href("lifetable")}">{t("life.home_link")}</a>'
    points = "".join(f"<li>{line}</li>" for line in pages_lifetable.home_points(ctx))
    points = f'<ul class="life-points">{points}</ul>' if points else ""
    return f"""
<section class="band" aria-labelledby="h-life">
  <h2 id="h-life">{t("life.home_title")}</h2>
  {points}
  {pages_lifetable.figure(ctx, "home-life")}
  <p class="caption">{link}</p>
</section>"""


def home(ctx: Context) -> str:
    t, cfg = ctx.t, ctx.cfg
    cohorts_link = f'<a href="{ctx.href("cohorts")}">{t("home.cohorts_link")}</a>'
    census_link = f'<a href="{ctx.href("cohorts", anchor="c-census")}">{t("home.census_chart_link")}</a>'
    label_link = f'<a href="{ctx.href("findings", anchor="f-label")}">{t("home.label_link")}</a>'
    label = pages_groups.label_values(ctx)
    return f"""{opening(ctx)}
{life_band(ctx)}
<section class="band" aria-labelledby="h-census">
  <h2 id="h-census">{census_title(ctx)}</h2>
  {pages_cohorts.census_figure(ctx, "census")}
  <p class="caption">{t("census.era", **pages_cohorts.era(ctx))} {t("home.census_chart_caption", link=census_link)}</p>
</section>
<section class="band" aria-labelledby="h-findings">
  <div class="split">
    <h2 id="h-findings">{findings_title(ctx)}</h2>
    {pages_groups.home_cards(ctx, config.get(cfg, "site.home_findings"))}
  </div>
</section>
{symbols_band(ctx)}
<section class="band" aria-labelledby="h-chart">
  <h2 id="h-chart">{t("home.label_title", **label)}</h2>
  {pages_cohorts.figure(ctx, "quarter", "overall")}
  <p class="caption">{t("home.label_text", link=label_link)} {t("home.chart_caption", link=cohorts_link)}</p>
</section>
{live(ctx)}
{check(ctx)}
{faq(ctx)}
{demo(ctx)}
"""


def summary(document: dict) -> dict:
    """What the home page's latest-snapshot block re-reads: the snapshot time and the counts by status."""
    return {
        "snapshot": document["snapshot_at"][:16].replace("T", " ") + " UTC",
        "counts": {s: document["counts"]["by_status"].get(s, 0) for s in ("active", "inactive", "untracked")},
    }
