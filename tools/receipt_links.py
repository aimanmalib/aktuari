"""Measure PRD H6 on a built site: every number on a findings page links to the receipts it was computed from.

For each finding page (`dapatan/<id>/` in every language) it reads the visible text of `<main>`. Each number outside a
chart must sit inside a link to the receipts page (`/resit/`, any language and anchor). Each chart (an `<svg>` in a
`<figure>`) must have a receipts link in its caption, since SVG labels repeat numbers the page states. The one number
not linked on purpose is the confidence level of an interval ("95% CI"), a definition from config rather than a
measurement; it is counted as such. Group names are marked `data-name` by the page and are not numbers.

    python tools/receipt_links.py [_site] [--confidence 0.95]

Exit 0 when nothing is unlinked, 1 when something is, 2 when there is no finding page to check.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

NUMBER = re.compile(r"\d[\d,.]*\d|\d")
VOID = {"br", "img", "hr", "input", "meta", "link", "source", "wbr"}


def is_receipts(href: str | None) -> bool:
    return bool(href) and re.search(r"(^|/)resit/", href) is not None


@dataclass
class PageCount:
    path: str
    numbers: int = 0
    linked: int = 0
    definitions: int = 0
    unlinked: list[str] = field(default_factory=list)
    charts: int = 0
    charts_unlinked: int = 0


class _Reader(HTMLParser):
    def __init__(self, count: PageCount, level: str):
        super().__init__(convert_charrefs=True)
        self.count, self.level = count, level
        self.stack: list[tuple[str, bool, bool]] = []  # (tag, opens a receipts link, is a name)
        self.in_main = False
        self.figure: dict | None = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "main":
            self.in_main = True
        if tag == "figure":
            self.figure = {"svg": False, "link": False, "caption": False}
        if self.figure is not None:
            self.figure["svg"] |= tag == "svg"
            self.figure["caption"] |= tag == "figcaption"
            if tag == "a" and self.in_tag("figcaption") and is_receipts(attrs.get("href")):
                self.figure["link"] = True
        if tag not in VOID:
            self.stack.append((tag, tag == "a" and is_receipts(attrs.get("href")), "data-name" in attrs))

    def handle_endtag(self, tag):
        if tag == "figure" and self.figure is not None:
            if self.figure["svg"]:
                self.count.charts += 1
                self.count.charts_unlinked += not self.figure["link"]
            self.figure = None
        if tag == "main":
            self.in_main = False
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def in_tag(self, tag: str) -> bool:
        return any(entry[0] == tag for entry in self.stack)

    def handle_data(self, data):
        if not self.in_main or any(entry[2] for entry in self.stack):
            return
        if self.in_tag("svg") or self.in_tag("script") or self.in_tag("style"):
            return
        linked = any(entry[1] for entry in self.stack)
        for match in NUMBER.finditer(data):
            self.count.numbers += 1
            if linked:
                self.count.linked += 1
            elif match.group() == self.level and data[match.end() : match.end() + 1] == "%":
                self.count.definitions += 1
            else:
                context = data[max(0, match.start() - 30) : match.end() + 30].strip()
                self.count.unlinked.append(f"{match.group()!r} in “{context}”")


def check_page(path: Path, confidence: float) -> PageCount:
    count = PageCount(str(path))
    reader = _Reader(count, f"{round(confidence * 100):g}")
    reader.feed(path.read_text(encoding="utf-8"))
    reader.close()
    return count


def finding_pages(site: Path) -> list[Path]:
    return sorted(site.glob("dapatan/*/index.html")) + sorted(site.glob("*/dapatan/*/index.html"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("site", nargs="?", default="_site")
    parser.add_argument("--confidence", type=float, default=0.95)
    args = parser.parse_args(argv)
    pages = finding_pages(Path(args.site))
    if not pages:
        print(f"receipt-links: FAIL: no finding page under {args.site}", file=sys.stderr)
        return 2
    counts = [check_page(page, args.confidence) for page in pages]
    for count in counts:
        for item in count.unlinked:
            print(f"receipt-links: UNLINKED {count.path}: {item}")
        if count.charts_unlinked:
            print(f"receipt-links: CHART WITHOUT RECEIPTS LINK {count.path}: {count.charts_unlinked}")
    numbers = sum(c.numbers for c in counts)
    linked = sum(c.linked for c in counts)
    definitions = sum(c.definitions for c in counts)
    unlinked = sum(len(c.unlinked) for c in counts)
    charts, bare = sum(c.charts for c in counts), sum(c.charts_unlinked for c in counts)
    print(
        f"receipt-links: {len(pages)} finding pages; {numbers} numbers: {linked} linked to receipts, "
        f"{definitions} confidence levels, {unlinked} unlinked; {charts} charts, {bare} without a receipts link"
    )
    return 1 if unlinked or bare else 0


if __name__ == "__main__":
    sys.exit(main())
