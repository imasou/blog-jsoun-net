"""Blog posts read from content/posts/."""

from __future__ import annotations

import datetime
import html
import markdown
import pathlib
import re
from dataclasses import dataclass
from urllib.parse import urljoin


EXTENSIONS = ["tables", "fenced_code", "toc", "sane_lists"]


@dataclass
class Post:
    """The Post part of the builder."""

    date: datetime.date
    slug: str
    title: str
    # HTML, may be empty
    summary: str
    # HTML of everything, title included
    body: str
    # HTML without the title and date: what the feeds carry
    text: str
    toc: list


def load_post(path: pathlib.Path) -> Post:
    """Read one post file."""
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})-([a-z0-9-]+)", path.stem)
    if not m:
        raise SystemExit(
            (
                f"{path.name}: post files are named YYYY-MM-DD-slug.md "
                f"(lowercase, digits, hyphens)"
            )
        )
    date = datetime.date.fromisoformat(m.group(1))
    src = path.read_text(encoding="utf-8").strip()
    t = re.match(r"# +(.+)", src)
    if not t:
        raise SystemExit(f"{path.name}: the first line must be '# title'")
    title, rest = t.group(1).strip(), src[t.end() :].strip()
    s = re.match(r"((?:>.*(?:\n|$))+)", rest)
    summary = markdown.markdown(re.sub(r"(?m)^> ?", "", s.group(1))) if s else ""
    md = markdown.Markdown(extensions=EXTENSIONS)
    body = md.convert(f"# {title}\n\n*{date.isoformat()}*\n\n{rest}")
    text = markdown.markdown(rest, extensions=EXTENSIONS)
    return Post(date, m.group(2), title, summary, body, text, md.toc_tokens)


def absolute(fragment: str, page: str) -> str:
    """Feed readers show posts away from the site, so make every link and image address
    absolute."""
    return re.sub(
        r'\b(href|src)="([^"]*)"',
        lambda m: (
            f'{m.group(1)}="{html.escape(urljoin(page, html.unescape(m.group(2))))}"'
        ),
        fragment,
    )
