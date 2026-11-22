"""Small rendering helpers: escaping, locale text with HTML values, numbers, and a minimal Markdown subset."""

from __future__ import annotations

import html
import re


def esc(value) -> str:
    return html.escape(str(value), quote=True)


class Text:
    """Locale strings. `t(key, **values)` escapes the string, then fills `{name}` with values that are already HTML."""

    def __init__(self, code: str, strings: dict[str, str]):
        self.code = code
        self.strings = strings

    def __call__(self, key: str, **values) -> str:
        template = esc(self.strings[key])
        return re.sub(r"\{(\w+)\}", lambda m: str(values[m.group(1)]), template)

    def raw(self, key: str) -> str:
        return self.strings[key]


def integer(value: int) -> str:
    return f"{value:,}"


def percent(share: float) -> str:
    """0.7021 -> '70.2%'. One decimal: the curves are drawn from hundreds to thousands of assets."""
    return f"{share * 100:.1f}%"


def percent_range(lower: float, upper: float) -> str:
    return f"{lower * 100:.1f}–{upper * 100:.1f}%"


def months(value: float) -> str:
    return f"{value:.1f}"


INLINE_CODE = re.compile(r"`([^`]+)`")
INLINE_EM = re.compile(r"\*([^*]+)\*")
INLINE_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


def inline(text: str) -> str:
    out = esc(text)
    out = INLINE_CODE.sub(lambda m: f"<code>{m.group(1)}</code>", out)
    out = INLINE_LINK.sub(lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', out)
    return INLINE_EM.sub(lambda m: f"<em>{m.group(1)}</em>", out)


def markdown(text: str) -> str:
    """Paragraphs, `## ` headings and `- ` lists, with inline code, emphasis and links. Enough for kandungan/."""
    blocks = [b.strip("\n") for b in re.split(r"\n\s*\n", text.strip()) if b.strip()]
    out = []
    for block in blocks:
        lines = block.splitlines()
        if block.startswith("## "):
            out.append(f"<h2>{inline(block[3:].strip())}</h2>")
        elif all(line.startswith("- ") for line in lines):
            items = "".join(f"<li>{inline(line[2:].strip())}</li>" for line in lines)
            out.append(f"<ul>{items}</ul>")
        else:
            out.append(f"<p>{inline(' '.join(line.strip() for line in lines))}</p>")
    return "\n".join(out)
