"""Small HTML helpers."""

from __future__ import annotations

import re
from urllib.parse import urlsplit


def flatten(tokens: list[dict], max_level: int = 2):
    """Walk the table-of-contents tree, yielding headings up to max_level."""
    for t in tokens:
        if t["level"] <= max_level:
            yield t
        yield from flatten(t["children"], max_level)


def collapsible(body: str) -> str:
    """Wrap each heading (h1-h3) and what follows it in <details open>.

    A horizontal rule (---) closes every open section, so each rule-separated block
    stands alone.
    """
    out: list[str] = []
    stack: list[int] = []
    pos = 0
    for m in re.finditer(r'(<h([1-3]) id="[^"]*">.*?</h\2>)|(<hr ?/?>)', body, re.S):
        out.append(body[pos : m.start()])
        pos = m.end()
        if m.group(3):
            out.append("</details>\n" * len(stack))
            stack.clear()
            out.append(m.group(3))
        else:
            level = int(m.group(2))
            while stack and stack[-1] >= level:
                stack.pop()
                out.append("</details>\n")
            out.append(f"<details open>\n<summary>{m.group(1)}</summary>")
            stack.append(level)
    out.append(body[pos:])
    out.append("</details>\n" * len(stack))
    return "".join(out)


def external_links(page: str, own_urls: tuple[str, ...] = ()) -> str:
    """Open other people's sites and PDFs in a new tab. Your own sites (own_urls),
    mailto: and same-site pages stay in this one."""
    own = {urlsplit(url).hostname for url in own_urls}

    def repl(m: re.Match) -> str:
        """Add the new-tab attributes to one link."""
        before, href, after = m.group(1), m.group(2), m.group(3)
        if "target=" in before + after:
            return m.group(0)
        path = href.split("#")[0].split("?")[0].lower()
        elsewhere = bool(re.match(r"https?://", href)) and (
            urlsplit(href).hostname not in own
        )
        if elsewhere or path.endswith(".pdf"):
            return (
                f'<a {before}href="{href}"{after} target="_blank" '
                f'rel="noopener noreferrer">'
            )
        return m.group(0)

    return re.sub(r'<a\s([^>]*?)href="([^"]*)"([^>]*)>', repl, page)
