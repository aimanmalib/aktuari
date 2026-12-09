"""Read and check config/aktuari.json. Every value that may change lives in that file; code only reads it."""

from __future__ import annotations

import ipaddress
import json
import os
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "config" / "aktuari.json"
ENV_PATH = "AKTUARI_CONFIG"

# Dotted path -> required type. A missing key or a wrong type is a config error.
SCHEMA: dict[str, type | tuple[type, ...]] = {
    "site.name": str,
    "site.tagline": dict,
    "site.url": str,
    "site.default_locale": str,
    "site.locales": list,
    "site.attribution_url": str,
    "site.life_table_months": list,
    "site.days_per_month": (int, float),
    "site.home_findings": int,
    "site.home_census_below": float,
    "site.share_year_step.wide": int,
    "site.share_year_step.narrow": int,
    "site.video_url": str,
    "site.demo_commands": list,
    "site.faq": list,
    "site.live_proof_asset": int,
    "site.preview_bots": list,
    "social.image_max_kb": int,
    "social.readme_shots.desktop.path": str,
    "social.readme_shots.desktop.viewport": list,
    "social.readme_shots.mobile.path": str,
    "social.readme_shots.mobile.device": str,
    "site.shots.dir": str,
    "site.shots.max_kb": int,
    "site.shots.phone.path": str,
    "site.shots.phone.device": str,
    "site.shots.phone.out_width": int,
    "site.shots.browser.path": str,
    "site.shots.browser.viewport": list,
    "site.shots.browser.out_width": int,
    "event.name": str,
    "api.base_url": str,
    "api.keyless_base_url": str,
    "api.key_env": str,
    "api.key_header": str,
    "api.user_agent": str,
    "api.keyless_max_calls_per_run": int,
    "api.keyless_min_interval_seconds": (int, float),
    "api.keyed_min_interval_seconds": (int, float),
    "api.timeout_seconds": (int, float),
    "api.retry.max_attempts": int,
    "api.retry.backoff_seconds": (int, float),
    "api.retry.backoff_factor": (int, float),
    "api.retry.statuses": list,
    "api.retry.stop_error_codes": list,
    "api.map.path": str,
    "api.map.page_size": int,
    "api.map.listing_statuses": list,
    "api.map.aux": str,
    "api.info.path": str,
    "api.info.batch_size": int,
    "api.info.params": dict,
    "api.listings_latest.path": str,
    "api.listings_latest.limit": int,
    "api.credits.map_per_call": int,
    "api.credits.info_ids_per_credit": int,
    "api.credits.listings_per_credit": int,
    "api.credits.key_info_per_call": int,
    "api.credits.historical_per_credit": int,
    "api.listings_historical.path": str,
    "api.listings_historical.recent_months": int,
    "api.listings_historical.plan_history_months": (int, type(None)),
    "api.listings_historical.limit": int,
    "api.listings_historical.first_year": int,
    "api.listings_historical.last_year": int,
    "api.listings_historical.month_days": list,
    "api.rankings.path": str,
    "api.rankings.first_date": str,
    "api.rankings.last_date": str,
    "api.rankings.limit": int,
    "api.rankings.paginate": bool,
    "api.rankings.max_pages_per_date": int,
    "api.rankings.credit_cap": int,
    "api.rankings.probe_date": str,
    "api.rankings.info_check.path": str,
    "api.rankings.info_check.params": dict,
    "api.rankings.info_check.max_credits": int,
    "fixtures.keyless_dir": str,
    "fixtures.keyless": list,
    "fixtures.keep_fields": list,
    "fixtures.keep_platform_fields": list,
    "definitions.birth_field": str,
    "definitions.birth_fallback_field": str,
    "definitions.death_status": str,
    "definitions.death_time_field": str,
    "definitions.excluded_statuses": list,
    "definitions.cohort": str,
    "definitions.min_n_per_curve": int,
    "definitions.horizons_months": list,
    "definitions.confidence_level": float,
    "groups.tags.top_n": int,
    "groups.tags.born_on_or_after": str,
    "groups.tags.exclude_patterns": list,
    "groups.tags.no_tag_key": str,
    "groups.tags.frozen": bool,
    "groups.tags.list": list,
    "groups.chains.top_n": int,
    "groups.chains.native_key": str,
    "groups.chains.other_key": str,
    "groups.chains.derivatives_key": str,
    "groups.chains.derivatives_name_suffixes": list,
    "groups.chains.frozen": bool,
    "groups.chains.list": list,
    "share.birth_field": str,
    "share.inactive_status": str,
    "share.excluded_statuses": list,
    "share.min_n_per_group": int,
    "census.year_field": str,
    "census.active_status": str,
    "census.confidence_level": float,
    "census.min_n_per_year": int,
    "census.era_year": int,
    "census.fate_bridge_date": str,
    "year_findings.dimensions": list,
    "year_findings.exclude_current_year": bool,
    "symbols.top_n": int,
    "symbols.spotlight": list,
    "findings.min_n_per_group": int,
    "findings.min_diff_points": (int, float),
    "findings.max_per_group": int,
    "findings.require_non_overlapping_ci": bool,
    "findings.min_count": int,
    "findings.max_count": int,
    "findings.order": list,
    "findings.exclude_groups": list,
    "findings.fate_min_n": int,
    "refresh.daily_time_local": str,
    "refresh.timezone": str,
    "refresh.basic_from": str,
    "refresh.basic_daily_credit_budget": int,
    "refresh.uptime_monitor_until": str,
    "proof.endpoint": str,
    "proof.cache_seconds": int,
    "proof.global_per_minute": int,
    "proof.per_ip_per_minute": int,
    "proof.shutdown_below_monthly_credits": int,
    "proof.basic_monthly_credits": int,
    "proof.month_used_at_basic": int,
    "proof.excerpt_fields": list,
    "proof.max_attempts": int,
    "proof.key_info_endpoint": str,
    "proof.key_info_seconds": int,
    "proof.cache_max_entries": int,
    "proof.max_id_digits": int,
    "proof.cloudflare_ranges": list,
    "proof.proxy_ranges": list,
    "proof.recorded.response": str,
    "proof.recorded.receipts": str,
    "proof.recorded.receipt_name": str,
    "server.host": str,
    "server.port": int,
    "server.html_cache_control": str,
    "server.asset_cache_control": str,
    "server.error_cache_control": str,
    "server.api_cache_control": str,
    "paths.database": str,
    "paths.raw_dir": str,
    "paths.site_dir": str,
    "paths.model": str,
    "paths.fixture_model": str,
    "paths.catalogue": str,
    "paths.fixture_catalogue": str,
    "paths.proof_database": str,
    "paths.proof_raw_dir": str,
    "paths.rankings_database": str,
    "paths.rankings_raw_dir": str,
    "paths.life_table": str,
    "paths.fixture_life_table": str,
    "life_table.enabled": bool,
    "life_table.index_dir": str,
    "life_table.exit_after_missing": int,
    "life_table.gap_report_months": int,
    "life_table.exclude_first_snapshot": bool,
    "life_table.horizons_months": list,
    "life_table.headline_months": int,
    "life_table.per": int,
    "life_table.min_cohort": int,
    "life_table.min_at_risk": int,
    "life_table.curve_step_months": int,
    "life_table.compare.min_n": int,
    "life_table.compare.months": int,
    "life_table.compare.min_gap_points": (int, float),
    "life_table.compare.p_max": float,
    "life_table.compare.skip_groups": list,
    "life_table.backtest.months": int,
    "rank_hazard.window_months": int,
    "rank_hazard.rank_bands": list,
    "rank_hazard.age_bands_months": list,
    "rank_hazard.min_assets": int,
    "rank_hazard.top_exits_max": int,
    "rank_chart.max_rank": int,
    "rank_chart.rank_ticks": list,
    "rank_chart.exit_window_months": int,
    "assets.similar_count": int,
    "assets.page_statuses": list,
    "assets.similar_statuses": list,
    "receipts.open_up_to": int,
    "receipts.rows_per_endpoint": int,
    "search.max_results": int,
    "search.index_dir": str,
    "search.id_dir": str,
    "search.id_bucket": int,
}

TIMESTAMP_KEYS = ("refresh.basic_from", "refresh.uptime_monitor_until")


class ConfigError(ValueError):
    """The config file is missing, unreadable or does not match SCHEMA."""


def get(cfg: dict, dotted: str):
    """Value at a dotted path such as 'api.map.page_size'. Raises KeyError when absent."""
    node = cfg
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            raise KeyError(dotted)
        node = node[part]
    return node


def parse_utc(text: str) -> datetime:
    """ISO 8601 timestamp ending in Z -> aware UTC datetime."""
    if not text.endswith("Z"):
        raise ValueError(f"timestamp must end in Z (UTC): {text!r}")
    return datetime.fromisoformat(text[:-1]).replace(tzinfo=UTC)


def validate(cfg: dict) -> list[str]:
    """Every problem found, as readable sentences. An empty list means the config is usable."""
    errors: list[str] = []
    for dotted, kind in SCHEMA.items():
        try:
            value = get(cfg, dotted)
        except KeyError:
            errors.append(f"missing key: {dotted}")
            continue
        # bool is a subclass of int; do not accept true/false where a number is expected.
        if isinstance(value, bool) and kind is not bool:
            errors.append(f"{dotted}: expected {_kind_name(kind)}, got bool")
        elif not isinstance(value, kind):
            errors.append(f"{dotted}: expected {_kind_name(kind)}, got {type(value).__name__}")
    if errors:
        return errors
    for dotted in TIMESTAMP_KEYS:
        try:
            parse_utc(get(cfg, dotted))
        except ValueError as exc:
            errors.append(f"{dotted}: {exc}")
    locales = get(cfg, "site.locales")
    if get(cfg, "site.default_locale") not in locales:
        errors.append("site.default_locale is not listed in site.locales")
    missing = [loc for loc in locales if not str(get(cfg, "site.tagline").get(loc, "")).strip()]
    if missing:
        errors.append(f"site.tagline has no text for: {', '.join(missing)}")
    if not 0 < get(cfg, "definitions.confidence_level") < 1:
        errors.append("definitions.confidence_level must be between 0 and 1")
    if not set(get(cfg, "year_findings.dimensions")) <= {"chain", "tag"}:
        errors.append("year_findings.dimensions may only name chain and tag")
    if get(cfg, "findings.min_count") > get(cfg, "findings.max_count"):
        errors.append("findings.min_count is greater than findings.max_count")
    for dotted in (
        "api.map.page_size",
        "api.info.batch_size",
        "api.keyless_max_calls_per_run",
        "definitions.min_n_per_curve",
        "proof.cache_seconds",
        "proof.key_info_seconds",
        "proof.max_attempts",
        "proof.cache_max_entries",
        "proof.max_id_digits",
        "proof.global_per_minute",
        "proof.per_ip_per_minute",
        "site.days_per_month",
        "site.share_year_step.wide",
        "site.share_year_step.narrow",
        "site.shots.max_kb",
        "social.image_max_kb",
        "site.shots.phone.out_width",
        "site.shots.browser.out_width",
    ):
        if get(cfg, dotted) <= 0:
            errors.append(f"{dotted} must be positive")
    for dotted in ("proof.cloudflare_ranges", "proof.proxy_ranges"):
        for text in get(cfg, dotted):
            try:
                ipaddress.ip_network(str(text))
            except ValueError:
                errors.append(f"{dotted}: not a network: {text}")
    errors += _site_errors(cfg)
    from aktuari import drawdown, rank_hazard, survivorship  # import this module; loaded here to avoid a cycle

    errors += rank_hazard.config_errors(cfg) + survivorship.config_errors(cfg) + drawdown.config_errors(cfg)
    if len(get(cfg, "fixtures.keyless")) > get(cfg, "api.keyless_max_calls_per_run"):
        errors.append("fixtures.keyless lists more calls than api.keyless_max_calls_per_run allows")
    return errors


def _site_errors(cfg: dict) -> list[str]:
    """The home page lists: FAQ ids, demo commands, preview bots, frame paths and the browser viewport."""
    errors = []
    faq = get(cfg, "site.faq")
    if not faq or not all(isinstance(k, str) and k.isidentifier() for k in faq) or len(set(faq)) != len(faq):
        errors.append("site.faq must be a non-empty list of distinct ids (letters, digits, _)")
    if not get(cfg, "site.demo_commands") or not all(isinstance(c, str) and c for c in get(cfg, "site.demo_commands")):
        errors.append("site.demo_commands must be a non-empty list of commands")
    bots = get(cfg, "site.preview_bots")
    if not bots or not all(isinstance(b, str) and b and not any(c.isspace() or c in ":#" for c in b) for b in bots):
        errors.append("site.preview_bots must be a non-empty list of user-agent tokens (no spaces, ':' or '#')")
    errors += _demo_video_errors(cfg.get("demo_video"))
    errors += _examples_errors(cfg.get("home", {}).get("examples"))
    video = get(cfg, "site.video_url")
    if video and not video.startswith("https://"):
        errors.append("site.video_url must be empty or an https:// URL")
    for frame in ("phone", "browser"):
        path = get(cfg, f"site.shots.{frame}.path").split("#", 1)[0]
        if not (path.startswith("/") and path.endswith("/")):
            errors.append(f"site.shots.{frame}.path must start and end with / (before an optional #anchor)")
    viewport = get(cfg, "site.shots.browser.viewport")
    if len(viewport) != 2 or not all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in viewport):
        errors.append("site.shots.browser.viewport must be [width, height] in pixels")
    return errors


def _demo_video_errors(demo: object) -> list[str]:
    """`demo_video` is optional; when present it is {url: https://..., seconds: whole seconds > 0}."""
    if demo is None:
        return []
    url = demo.get("url") if isinstance(demo, dict) else None
    seconds = demo.get("seconds") if isinstance(demo, dict) else None
    if not (isinstance(url, str) and (url == "" or url.startswith("https://"))):
        return ["demo_video.url must be empty or an https:// URL"]
    if url and not (isinstance(seconds, int) and not isinstance(seconds, bool) and seconds > 0):
        return ["demo_video.seconds must be a whole number of seconds above 0"]
    return []


def _examples_errors(examples: object) -> list[str]:
    """`home.examples` is optional; when present each entry is {id: catalogue id > 0} or {symbol: text}."""
    if examples is None:
        return []

    def ok(entry: object) -> bool:
        if not isinstance(entry, dict) or len(entry) != 1:
            return False
        value = entry.get("id", entry.get("symbol"))
        if "id" in entry:
            return isinstance(value, int) and not isinstance(value, bool) and value > 0
        return isinstance(value, str) and bool(value.strip())

    if not isinstance(examples, list) or not all(ok(e) for e in examples):
        return ['home.examples must be a list of {"id": catalogue id} or {"symbol": text} entries']
    return []


def _kind_name(kind: type | tuple[type, ...]) -> str:
    kinds = kind if isinstance(kind, tuple) else (kind,)
    return " or ".join(k.__name__ for k in kinds)


def config_path() -> Path:
    return Path(os.environ.get(ENV_PATH) or DEFAULT_PATH)


def load(path: Path | str | None = None) -> dict:
    """Load and check the config. Raises ConfigError listing every problem."""
    target = Path(path) if path else config_path()
    try:
        cfg = json.loads(target.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"cannot read {target}: {exc.strerror}") from exc
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{target} is not valid JSON: {exc}") from exc
    if not isinstance(cfg, dict):
        raise ConfigError(f"{target}: top level must be an object")
    errors = validate(cfg)
    if errors:
        raise ConfigError(f"{target}: " + "; ".join(errors))
    return cfg


def refresh_mode(cfg: dict, now: datetime) -> str:
    """'event' (full daily refresh) before refresh.basic_from, 'basic' (budgeted refresh) from then on."""
    return "basic" if now >= parse_utc(get(cfg, "refresh.basic_from")) else "event"
