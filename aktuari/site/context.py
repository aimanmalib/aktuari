"""What every page function receives: locale text, config, model, and how to link to other pages."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from aktuari import config
from aktuari.catalogue import Assets
from aktuari.site.fmt import Text, esc, markdown

# Page key -> path under the locale root, the same in every language. `{slug}` pages are built once per group or
# finding in the model, and once per asset in the catalogue.
PATHS = {
    "home": "",
    "search": "cari/",
    "asset": "aset/{slug}/",
    "asset_client": "aset/",
    "cohorts": "kohort/",
    "cohort": "kohort/{slug}/",
    "fate": "nasib/",
    "findings": "dapatan/",
    "finding": "dapatan/{slug}/",
    "method": "kaedah/",
    "symbols": "simbol/",
    "lifetable": "jadual-hayat/",
    "portfolio": "semak/",
    "receipts": "resit/",
    "feedback": "maklum-balas/",
    "notfound": "404/",  # served with status 404 for any address without a file (aktuari.server)
}
# Pages listed in the navigation (the brand mark links home); a detail page marks its index page as current.
NAV = ("search", "lifetable", "cohorts", "fate", "findings", "method", "receipts", "feedback")
NOT_FOUND = "notfound"  # the page aktuari.server sends with status 404
PARENT = {"cohort": "cohorts", "finding": "findings", "asset": "search", "asset_client": "search"}
DATA_ANCHOR = "data"
RANKINGS_ANCHOR = "rankings"  # the life table's calls on the receipts page (listings/historical)
FATE_ANCHOR = "fate-finding"  # the fate finding's row on the fate page (aktuari.fate.finding)
DOWNLOADS = "data/"


def list_id(endpoint: str) -> str:
    """The id of one endpoint's folded list of calls on the receipts page."""
    return "e-" + "".join(c if c.isalnum() else "-" for c in endpoint).strip("-")


@dataclass(frozen=True)
class Context:
    t: Text
    cfg: dict
    model: dict
    root: Path
    built: tuple[str, ...]
    page: str = "home"
    slug: str = ""
    assets: Assets | None = None
    index_version: str = ""
    life: object | None = None  # aktuari.site.pages_lifetable.Life when life_table.enabled (ADR 0031)

    @property
    def code(self) -> str:
        return self.t.code

    def href(self, page: str, code: str | None = None, anchor: str = "", slug: str = "") -> str:
        code = code or self.code
        prefix = "" if code == config.get(self.cfg, "site.default_locale") else f"{code}/"
        path = PATHS[page].replace("{slug}", slug)
        return f"/{prefix}{path}" + (f"#{anchor}" if anchor else "")

    def here(self, code: str | None = None) -> str:
        """This page in another language."""
        return self.href(self.page, code, slug=self.slug)

    def num(self, text: str, anchor: str = DATA_ANCHOR) -> str:
        """A published number: always a link to where it comes from (PRD H6)."""
        return f'<a class="num" href="{self.href("receipts", anchor=anchor)}">{esc(text)}</a>'

    def census_num(self, text: str) -> str:
        """A count of the whole catalogue by listing status. Those come from the map responses alone, so the number
        links to that endpoint's calls; to the data section when no map response is behind the numbers (a sample)."""
        return self.num(text, self.endpoint_anchor(config.get(self.cfg, "api.map.path")))

    def endpoint_anchor(self, endpoint: str) -> str:
        """`endpoint`'s list of calls when a response the numbers were computed from came from it, else `#data`."""
        used = set(self.model["source"]["data_receipts"])
        if any(r.get("endpoint") == endpoint and r.get("sha256") in used for r in self.model["receipts"]):
            return list_id(endpoint)
        return DATA_ANCHOR

    def content(self, name: str) -> str:
        return markdown((self.root / "kandungan" / self.code / f"{name}.md").read_text(encoding="utf-8"))

    def optional_content(self, name: str) -> str:
        path = self.root / "kandungan" / self.code / f"{name}.md"
        return markdown(path.read_text(encoding="utf-8")) if path.exists() else ""

    def group_label(self, dimension: str, entry: dict) -> str:
        """A group's display label: its own label, or the locale text for the catch-all groups."""
        if entry.get("label"):
            return esc(entry["label"])
        roles = {
            config.get(self.cfg, "groups.tags.no_tag_key"): "no_tag",
            config.get(self.cfg, "groups.chains.native_key"): "native",
            config.get(self.cfg, "groups.chains.derivatives_key"): "derivatives",
            config.get(self.cfg, "groups.chains.other_key"): "other",
        }
        return self.t(f"cohorts.label_{roles.get(entry['key'], 'other')}")

    def group(self, dimension: str, key: str) -> dict | None:
        return next((g for g in self.model["groups"][dimension]["groups"] if g["key"] == key), None)

    def share_group(self, dimension: str, key: str) -> dict | None:
        return next((g for g in self.model["share"]["groups"][dimension] if g["key"] == key), None)
