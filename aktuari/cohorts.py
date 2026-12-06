"""Groups compared on the site (PRD K6, K7): birth quarter, primary tag and chain.

An asset record carries `birth` (ISO date or time, may be None), `tags` (list of CoinMarketCap tag slugs, may be empty)
and `platform` (None when the asset names no token platform, else a dict with at least `slug` and `name`). Assets
with no platform whose name ends in one of `groups.chains.derivatives_name_suffixes` ("... (Derivatives)") get a chain
group of their own instead of joining the no-platform group (ADR 0029). Group keys are lowercase and
URL-safe, so a page path can be built from `<dimension>-<key>`.

The tag and chain lists are read from config when frozen there (`groups.tags.list`, `groups.chains.list`); until they
are frozen they are ranked from the assets given, with the same rule.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from datetime import datetime

from aktuari import config

DIMENSIONS = ("quarter", "tag", "chain")
SAFE_KEY = re.compile(r"[^a-z0-9]+")


def safe_key(text: str) -> str:
    """'Ethereum (ERC-20)' -> 'ethereum-erc-20'."""
    return SAFE_KEY.sub("-", text.lower()).strip("-") or "unnamed"


def quarter_key(birth: datetime) -> str:
    return f"{birth.year}-q{(birth.month - 1) // 3 + 1}"


def quarter_label(key: str) -> str:
    year, quarter = key.split("-q")
    return f"{year} Q{quarter}"


def _born_on_or_after(asset: dict, cutoff: str, parse) -> bool:
    return bool(asset.get("birth")) and parse(asset["birth"]) >= parse(cutoff)


def _ranked_statuses(assets: Iterable[dict], cfg: dict) -> Iterable[dict]:
    """Assets that enter the analysis: statuses in `definitions.excluded_statuses` (untracked) do not pick groups."""
    excluded = set(config.get(cfg, "definitions.excluded_statuses"))
    return (asset for asset in assets if asset.get("status") not in excluded)


def rank_tags(assets: Iterable[dict], cfg: dict, parse) -> list[str]:
    """The most frequent tags among assets born on or after the cutoff, skipping portfolio and launch tags."""
    rule = config.get(cfg, "groups.tags")
    if rule["frozen"] or rule["list"]:
        return list(rule["list"])
    patterns = rule["exclude_patterns"]
    counts: Counter = Counter()
    for asset in _ranked_statuses(assets, cfg):
        if not _born_on_or_after(asset, rule["born_on_or_after"], parse):
            continue
        for tag in asset.get("tags") or []:
            if not any(p in tag for p in patterns):
                counts[tag] += 1
    return [tag for tag, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[: rule["top_n"]]]


def rank_chains(assets: Iterable[dict], cfg: dict) -> list[dict]:
    """The most frequent token platforms, as [{"slug", "name"}]; assets with no platform are their own group."""
    rule = config.get(cfg, "groups.chains")
    if rule["frozen"] or rule["list"]:
        return [dict(item) for item in rule["list"]]
    counts: Counter = Counter()
    names: dict[str, str] = {}
    for asset in _ranked_statuses(assets, cfg):
        platform = asset.get("platform")
        if platform:
            counts[platform["slug"]] += 1
            names.setdefault(platform["slug"], platform.get("name") or platform["slug"])
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[: rule["top_n"]]
    return [{"slug": slug, "name": names[slug]} for slug, _ in top]


class Grouper:
    """Assigns each asset one key per dimension. Build once per snapshot with the ranked lists."""

    def __init__(self, cfg: dict, tags: list[str], chains: list[dict], parse):
        self.parse = parse
        self.tags = tags
        self.no_tag = config.get(cfg, "groups.tags.no_tag_key")
        self.native = config.get(cfg, "groups.chains.native_key")
        self.other = config.get(cfg, "groups.chains.other_key")
        self.derivatives = config.get(cfg, "groups.chains.derivatives_key")
        self.suffixes = tuple(config.get(cfg, "groups.chains.derivatives_name_suffixes"))
        self.chains = {c["slug"]: c["name"] for c in chains}

    @classmethod
    def from_assets(cls, assets: list[dict], cfg: dict, parse) -> Grouper:
        return cls(cfg, rank_tags(assets, cfg, parse), rank_chains(assets, cfg), parse)

    def keys(self, asset: dict) -> dict[str, str | None]:
        birth = asset.get("birth")
        tags = set(asset.get("tags") or [])
        primary = next((t for t in self.tags if t in tags), self.no_tag)
        platform = asset.get("platform")
        chain = self.native
        if not platform and self.suffixes and str(asset.get("name") or "").endswith(self.suffixes):
            chain = self.derivatives
        if platform:
            chain = platform["slug"] if platform["slug"] in self.chains else self.other
        return {
            "quarter": quarter_key(self.parse(birth)) if birth else None,
            "tag": safe_key(primary),
            "chain": safe_key(chain),
        }

    def order(self, dimension: str, present: Iterable[str]) -> list[str]:
        """Display order: quarters by time; tags and chains in ranked order, the catch-all groups last."""
        present = set(present)
        if dimension == "quarter":
            return sorted(present)
        if dimension == "tag":
            ranked = [safe_key(t) for t in self.tags] + [self.no_tag]
        else:
            ranked = [self.native, self.derivatives] + [safe_key(s) for s in self.chains] + [self.other]
        return [key for key in ranked if key in present]

    def label(self, dimension: str, key: str) -> str | None:
        """Display label, or None for the catch-all groups (their label comes from the locale files)."""
        if dimension == "quarter":
            return quarter_label(key)
        if dimension == "tag":
            return None if key == self.no_tag else next((t for t in self.tags if safe_key(t) == key), key)
        if key in (self.native, self.derivatives, self.other):
            return None
        return next((n for s, n in self.chains.items() if safe_key(s) == key), key)


def page_slug(dimension: str, key: str) -> str:
    return f"{dimension}-{key}"
