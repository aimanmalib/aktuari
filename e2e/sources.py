"""Where the browser checks find their pages: a built site folder, or the live site at a URL.

Both answer `read(path)` with the page text (or None), so the page list is chosen the same way for each: the fixed
pages, one group with a share, one too small for a share, the first finding, a search with results and three asset
pages, in English and Malay. Groups and findings are taken from the links on their index pages, not from the folder
layout.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

FIXED = ["/", "/cari/", "/kohort/", "/nasib/", "/dapatan/", "/simbol/", "/kaedah/", "/resit/", "/maklum-balas/"]
DARK = ["/", "/kohort/", "/nasib/", "/kaedah/", "/resit/"]
SHARD_KEYS = [chr(c) for c in range(ord("a"), ord("z") + 1)] + [str(d) for d in range(10)] + ["other"]


class Folder:
    def __init__(self, root: Path):
        self.root = root

    def read(self, path: str) -> str | None:
        target = self.root / path.strip("/")
        if path.endswith("/"):
            target = target / "index.html"
        return target.read_text(encoding="utf-8") if target.is_file() else None


class Live:
    def __init__(self, base: str, timeout: float = 20):
        if not base.startswith(("http://", "https://")):
            raise ValueError(f"not an http(s) URL: {base}")
        self.base = base.rstrip("/")
        self.timeout = timeout

    def read(self, path: str) -> str | None:
        # The scheme is checked in __init__.
        request = urllib.request.Request(self.base + path, headers={"User-Agent": "aktuari-e2e"})  # noqa: S310
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:  # noqa: S310
                return response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise


def source(where: str) -> Folder | Live:
    return Live(where) if where.startswith(("http://", "https://")) else Folder(Path(where))


def index_rows(src) -> list[list]:
    rows = {}
    for key in SHARD_KEYS:
        text = src.read(f"/indeks/{key}.json")
        for row in json.loads(text)["rows"] if text else []:
            rows[row[0]] = row
    return [rows[k] for k in sorted(rows)]


def links(src, section: str) -> list[str]:
    """Sub-page links on a section's index page, in page order, without repeats."""
    found = re.findall(rf'href="(/{section}/[^"/?#]+/)"', src.read(f"/{section}/") or "")
    return list(dict.fromkeys(found))


def asset_pages(src, symbol: str) -> list[str]:
    """A search with results, one asset with a page that shares the symbol, one active asset with similar assets, one
    other inactive asset, and one untracked asset on the client-rendered page (ADR 0015, 0030)."""
    rows = index_rows(src)
    shared = next(r for r in rows if r[1] == symbol and src.read(f"/aset/{r[0]}/"))
    active = next(r for r in rows if r[3] == "active" and 'class="peers"' in (src.read(f"/aset/{r[0]}/") or ""))
    inactive = next(r for r in rows if r[3] == "inactive" and r is not shared)
    untracked = untracked_row(rows)
    return (
        [f"/cari/?q={symbol}"] + [f"/aset/{r[0]}/" for r in (shared, active, inactive)] + [f"/aset/?id={untracked[0]}"]
    )


def untracked_row(rows: list[list]) -> list:
    """The first untracked asset with a date added: it has no static page, only the client-rendered one (ADR 0030)."""
    return next(r for r in rows if r[3] == "untracked" and r[4])


HERE_MARK = re.compile(r'<g class="share-mark is-here">.*?</g>', re.S)


def has_share(text: str | None) -> bool:
    """A group page whose own mark on the chart carries a share (a dot), not only a count."""
    mark = HERE_MARK.search(text or "")
    return bool(mark) and 'class="share-dot"' in mark.group(0)


def pages(src, symbol: str) -> list[str]:
    groups = links(src, "kohort")
    drawn = [g for g in groups if has_share(src.read(g))]
    undrawn = [g for g in groups if g not in drawn]
    findings = links(src, "dapatan")
    english = FIXED + drawn[-1:] + undrawn[:1] + findings[:1] + asset_pages(src, symbol)
    return english + ["/ms" + path for path in english]
