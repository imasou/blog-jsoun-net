#!/usr/bin/env python3
"""Blog builder: content/posts/*.md + content/*.md + static/ -> public/, with Atom and RSS feeds.

    python3 build.py                  build into public/
    python3 build.py --serve          build, then serve public/ at http://localhost:8000
    python3 build.py --clean-urls     links like /post instead of post.html (or set CLEAN_URLS=1)

A post is content/posts/YYYY-MM-DD-slug.md: a '# title' line, an optional '> summary', then the text.
Files starting with _ are drafts and are not built. Settings live in site.toml.
"""
from __future__ import annotations

import argparse
import datetime
import email.utils
import functools
import html
import http.server
import os
import pathlib
import re
import shutil
from dataclasses import dataclass, field
from urllib.parse import urljoin

import markdown

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib

ROOT = pathlib.Path(__file__).resolve().parent
EXTENSIONS = ["tables", "fenced_code", "toc", "sane_lists"]

# Runs in <head> before first paint, so a saved light-theme choice does not flash dark.
# It also tells the browser which colour scheme to use for its own default background.
THEME_SNIPPET = (
    'document.documentElement.classList.add("js");'
    'try{var t=localStorage.getItem("theme");'
    'if(t==="light"||t==="dark"){document.documentElement.dataset.theme=t;'
    'document.querySelector("meta[name=color-scheme]").content=t}}catch(e){}'
)

TEMPLATE = """<!doctype html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
{description}
<meta name="color-scheme" content="dark">
<script>{theme_snippet}</script>
{styles}
{preload}
{prefetch}
{feed_head}
<script src="site.js" defer></script>
</head>
<body>

<header class="bar">
  <a class="name" href="{home}">{address}</a>
  <span class="meta">{status} · {updated}</span>
  <div class="tools">
    {feed_button}
    <button class="theme" type="button" aria-pressed="true" title="Toggle dark mode">dark</button>
  </div>
</header>

<div class="layout">
  <nav class="side sections" aria-label="on this page">
    <div class="track">
{sections}
    </div>
  </nav>

  <main>
    <article id="content" class="post-content">
{body}
    </article>
  </main>
{pages}
</div>

</body>
</html>
"""


def flatten(tokens: list[dict], max_level: int = 2):
    """Walk the table-of-contents tree, yielding headings up to max_level."""
    for t in tokens:
        if t["level"] <= max_level:
            yield t
        yield from flatten(t["children"], max_level)


def collapsible(body: str) -> str:
    """Wrap each heading (h1-h3) and what follows it in <details open>.

    A horizontal rule (---) closes every open section, so each rule-separated block stands alone.
    """
    out: list[str] = []
    stack: list[int] = []
    pos = 0
    for m in re.finditer(r'(<h([1-3]) id="[^"]*">.*?</h\2>)|(<hr ?/?>)', body, re.S):
        out.append(body[pos:m.start()])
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


def external_links(page: str) -> str:
    """Open links to other sites and to PDFs in a new tab. mailto: and same-site pages stay put."""
    def repl(m: re.Match) -> str:
        before, href, after = m.group(1), m.group(2), m.group(3)
        if "target=" in before + after:
            return m.group(0)
        path = href.split("#")[0].split("?")[0].lower()
        if re.match(r"https?://", href) or path.endswith(".pdf"):
            return f'<a {before}href="{href}"{after} target="_blank" rel="noopener noreferrer">'
        return m.group(0)
    return re.sub(r'<a\s([^>]*?)href="([^"]*)"([^>]*)>', repl, page)


# --------------------------------------------------------------------------------------------
# Settings and posts
# --------------------------------------------------------------------------------------------

@dataclass
class Config:
    """Settings from site.toml. Anything left out keeps the default below."""
    name: str = "Your Name"
    description: str = ""
    address: str = "example.com"
    status: str = "static"
    url: str = "https://example.com/"
    inline_css: bool = True
    preload_fonts: list[str] = field(default_factory=list)
    other_sites: list[tuple[str, str]] = field(default_factory=list)
    pages: list[tuple[str, str]] = field(default_factory=lambda: [("index", "posts")])

    SIMPLE = ("name", "description", "address", "status", "url", "inline_css", "preload_fonts")

    @classmethod
    def load(cls, path: pathlib.Path) -> "Config":
        cfg = cls()
        data = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        unknown = set(data) - set(cls.SIMPLE) - {"other_sites", "pages"}
        if unknown:
            raise SystemExit(f"site.toml: unknown setting(s): {', '.join(sorted(unknown))}")
        for key in cls.SIMPLE:
            if key in data:
                setattr(cfg, key, data[key])
        cfg.other_sites = [(s["label"], s["url"]) for s in data.get("other_sites", [])]
        if data.get("pages"):
            cfg.pages = [(p["file"], p.get("label", p["file"])) for p in data["pages"]]
        if not cfg.pages or cfg.pages[0][0] != "index":
            raise SystemExit('site.toml: the first [[pages]] entry must be file = "index"')
        return cfg


@dataclass
class Post:
    date: datetime.date
    slug: str
    title: str
    summary: str   # HTML, may be empty
    body: str      # HTML of everything, title included
    text: str      # HTML without the title and date: what the feeds carry
    toc: list


def load_post(path: pathlib.Path) -> Post:
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})-([a-z0-9-]+)", path.stem)
    if not m:
        raise SystemExit(f"{path.name}: post files are named YYYY-MM-DD-slug.md (lowercase, digits, hyphens)")
    date = datetime.date.fromisoformat(m.group(1))
    src = path.read_text(encoding="utf-8").strip()
    t = re.match(r"# +(.+)", src)
    if not t:
        raise SystemExit(f"{path.name}: the first line must be '# title'")
    title, rest = t.group(1).strip(), src[t.end():].strip()
    s = re.match(r"((?:>.*(?:\n|$))+)", rest)
    summary = markdown.markdown(re.sub(r"(?m)^> ?", "", s.group(1))) if s else ""
    md = markdown.Markdown(extensions=EXTENSIONS)
    body = md.convert(f"# {title}\n\n*{date.isoformat()}*\n\n{rest}")
    text = markdown.markdown(rest, extensions=EXTENSIONS)
    return Post(date, m.group(2), title, summary, body, text, md.toc_tokens)


def absolute(fragment: str, page: str) -> str:
    """Feed readers show posts away from the site, so make every link and image address absolute."""
    return re.sub(r'\b(href|src)="([^"]*)"',
                  lambda m: f'{m.group(1)}="{html.escape(urljoin(page, html.unescape(m.group(2))))}"', fragment)


# --------------------------------------------------------------------------------------------
# The builder
# --------------------------------------------------------------------------------------------

class Site:
    def __init__(self, root: pathlib.Path = ROOT, out: pathlib.Path | None = None,
                 clean_urls: bool = False):
        self.root = pathlib.Path(root)
        self.cfg = Config.load(self.root / "site.toml")
        self.content = self.root / "content"
        self.static = self.root / "static"
        self.out = pathlib.Path(out) if out else self.root / "public"
        self.clean_urls = clean_urls
        self.base = self.cfg.url.rstrip("/") + "/"

    def page_url(self, stem: str) -> str:
        if self.clean_urls:
            return "/" if stem == "index" else f"/{stem}"
        return f"{stem}.html"

    def posts(self) -> list[Post]:
        posts = [load_post(p) for p in sorted((self.content / "posts").glob("*.md")) if not p.name.startswith("_")]
        taken = {stem for stem, _ in self.cfg.pages}
        for p in posts:
            if p.slug in taken:
                raise SystemExit(f"two pages would be called '{p.slug}.html': rename the post")
            taken.add(p.slug)
        return sorted(posts, key=lambda p: (p.date, p.slug), reverse=True)

    # -- pages -----------------------------------------------------------------------------
    def _page_list(self, current: str) -> str:
        links = [f'      <a href="{self.page_url(stem)}"'
                 + (' aria-current="page"' if stem == current else "")
                 + f">{html.escape(label)}</a>" for stem, label in self.cfg.pages]
        links += [f'      <a class="ext" href="{html.escape(url)}">{html.escape(label)}</a>'
                  for label, url in self.cfg.other_sites]
        return ('\n  <nav class="side pages" aria-label="pages">\n    <div class="track">\n'
                + "\n".join(links) + "\n    </div>\n  </nav>")

    def render(self, stem: str, title: str, body: str, tokens: list, styles: str) -> str:
        cfg = self.cfg
        name = html.escape(cfg.name)
        sections = "\n".join(f'      <a href="#{t["id"]}">{html.escape(html.unescape(t["name"]))}</a>'
                             for t in flatten(tokens))
        page = TEMPLATE.format(
            title=name if stem == "index" else f"{html.escape(title)} - {name}",
            description=(f'<meta name="description" content="{html.escape(cfg.description)}">'
                         if cfg.description else ""),
            theme_snippet=THEME_SNIPPET,
            styles=styles,
            preload="\n".join(f'<link rel="preload" href="fonts/{f}" as="font" type="font/woff2" crossorigin>'
                              for f in cfg.preload_fonts),
            prefetch="",
            feed_head=(f'<link rel="alternate" type="application/atom+xml" title="{name}" href="atom.xml">\n'
                       f'<link rel="alternate" type="application/rss+xml" title="{name}" href="rss.xml">'),
            home=self.page_url("index"),
            address=html.escape(cfg.address),
            status=html.escape(cfg.status),
            updated=datetime.date.today().strftime("%B %Y").lower(),
            feed_button=('<a href="atom.xml" title="Atom feed">atom</a>\n'
                         '    <a href="rss.xml" title="RSS feed">rss</a>'),
            sections=sections,
            body=body,
            pages=self._page_list(stem),
        )
        return external_links(page)

    def index_body(self, posts: list[Post]) -> tuple[str, list]:
        src = self.content / "index.md"
        intro = src.read_text(encoding="utf-8") if src.exists() else f"# {self.cfg.name}"
        md = markdown.Markdown(extensions=EXTENSIONS)
        parts, tokens = [collapsible(md.convert(intro))], list(md.toc_tokens)
        for p in posts:
            parts.append(f'<h2 id="{p.slug}"><a href="{self.page_url(p.slug)}">{html.escape(p.title)}</a></h2>\n'
                         f"<p><em>{p.date.isoformat()}</em></p>\n{p.summary}")
            tokens.append({"level": 2, "id": p.slug, "name": p.title, "children": []})
        return "\n".join(parts), tokens

    # -- feeds -----------------------------------------------------------------------------
    def build_feeds(self, posts: list[Post]) -> None:
        esc = html.escape
        cfg, base = self.cfg, self.base
        newest = posts[0].date if posts else datetime.date.today()
        rfc822 = lambda d: email.utils.format_datetime(  # noqa: E731
            datetime.datetime(d.year, d.month, d.day, tzinfo=datetime.timezone.utc))
        atom = ['<?xml version="1.0" encoding="utf-8"?>', '<feed xmlns="http://www.w3.org/2005/Atom">',
                f"  <title>{esc(cfg.name)}</title>", f'  <link href="{base}atom.xml" rel="self"/>',
                f'  <link href="{base}"/>', f"  <id>{base}</id>", f"  <updated>{newest}T00:00:00Z</updated>",
                f"  <author><name>{esc(cfg.name)}</name></author>"]
        rss = ['<?xml version="1.0" encoding="utf-8"?>',
               '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">', "<channel>",
               f"  <title>{esc(cfg.name)}</title>", f"  <link>{base}</link>",
               f"  <description>{esc(cfg.description or cfg.name)}</description>",
               f'  <atom:link href="{base}rss.xml" rel="self" type="application/rss+xml"/>',
               f"  <lastBuildDate>{rfc822(newest)}</lastBuildDate>"]
        for p in posts:
            url = urljoin(base, self.page_url(p.slug))
            text = esc(absolute(p.text, url))
            atom += ["  <entry>", f"    <title>{esc(p.title)}</title>", f'    <link href="{url}"/>',
                     f"    <id>{url}</id>", f"    <updated>{p.date}T00:00:00Z</updated>",
                     f'    <content type="html">{text}</content>', "  </entry>"]
            rss += ["  <item>", f"    <title>{esc(p.title)}</title>", f"    <link>{url}</link>",
                    f"    <guid>{url}</guid>", f"    <pubDate>{rfc822(p.date)}</pubDate>",
                    f"    <description>{text}</description>", "  </item>"]
        (self.out / "atom.xml").write_text("\n".join(atom + ["</feed>"]) + "\n", encoding="utf-8")
        (self.out / "rss.xml").write_text("\n".join(rss + ["</channel>", "</rss>"]) + "\n", encoding="utf-8")

    def build(self) -> None:
        posts = self.posts()
        if self.out.exists():
            shutil.rmtree(self.out)
        shutil.copytree(self.static, self.out)
        css = (self.static / "style.css").read_text(encoding="utf-8")
        styles = f"<style>{css}</style>" if self.cfg.inline_css else '<link rel="stylesheet" href="style.css">'

        def write(stem, title, body, tokens):
            (self.out / f"{stem}.html").write_text(self.render(stem, title, body, tokens, styles), encoding="utf-8")

        write("index", self.cfg.name, *self.index_body(posts))
        for stem, label in self.cfg.pages[1:]:
            md = markdown.Markdown(extensions=EXTENSIONS)
            body = collapsible(md.convert((self.content / f"{stem}.md").read_text(encoding="utf-8")))
            write(stem, label, body, md.toc_tokens)
        for p in posts:
            write(p.slug, p.title, collapsible(p.body), p.toc)
        self.build_feeds(posts)
        print(f"{len(posts)} posts -> {self.out.name}/ (with atom.xml, rss.xml)")


# --------------------------------------------------------------------------------------------
# Local preview server
# --------------------------------------------------------------------------------------------

class Handler(http.server.SimpleHTTPRequestHandler):
    """Static file server that also answers /notes with notes.html, like most static hosts do."""
    def translate_path(self, path: str) -> str:
        p = super().translate_path(path)
        if not os.path.exists(p) and os.path.exists(p + ".html"):
            return p + ".html"
        return p


def serve(directory: pathlib.Path, port: int) -> None:
    handler = functools.partial(Handler, directory=str(directory))
    print(f"serving http://localhost:{port} (Ctrl-C to stop)")
    try:
        http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()
    except KeyboardInterrupt:
        pass


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the static site into public/.")
    ap.add_argument("--serve", action="store_true", help="serve public/ locally after building")
    ap.add_argument("--port", type=int, default=8000, help="port for --serve (default 8000)")
    ap.add_argument("--clean-urls", action="store_true",
                    help="use /notes instead of notes.html (also enabled by CLEAN_URLS=1)")
    args = ap.parse_args(argv)
    site = Site(clean_urls=args.clean_urls or os.environ.get("CLEAN_URLS") == "1")
    site.build()
    if args.serve:
        serve(site.out, args.port)


if __name__ == "__main__":
    main()
