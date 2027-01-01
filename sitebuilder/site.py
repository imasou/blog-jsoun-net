"""Builds every page into public/."""

from __future__ import annotations

import datetime
import html
import markdown
import pathlib
import shutil

from .feeds import FeedMixin
from .markup import collapsible
from .markup import external_links
from .markup import flatten
from .paths import ROOT
from .posts import EXTENSIONS
from .posts import Post
from .posts import load_post
from .settings import Config
from .template import TEMPLATE
from .template import THEME_SNIPPET


class Site(FeedMixin):
    """The Site part of the builder."""

    def __init__(
        self,
        root: pathlib.Path = ROOT,
        out: pathlib.Path | None = None,
        clean_urls: bool = False,
    ):
        """Read settings and remember where files live."""
        self.root = pathlib.Path(root)
        self.cfg = Config.load(self.root / "site.toml")
        self.content = self.root / "content"
        self.static = self.root / "static"
        self.out = pathlib.Path(out) if out else self.root / "public"
        self.clean_urls = clean_urls
        self.base = self.cfg.url.rstrip("/") + "/"

    def page_url(self, stem: str) -> str:
        """Address of a page."""
        if self.clean_urls:
            return "/" if stem == "index" else f"/{stem}"
        return f"{stem}.html"

    def posts(self) -> list[Post]:
        """All published posts, newest first."""
        posts = [
            load_post(p)
            for p in sorted((self.content / "posts").glob("*.md"))
            if not p.name.startswith("_")
        ]
        taken = {stem for stem, _ in self.cfg.pages}
        for p in posts:
            if p.slug in taken:
                raise SystemExit(
                    f"two pages would be called '{p.slug}.html': rename the post"
                )
            taken.add(p.slug)
        return sorted(posts, key=lambda p: (p.date, p.slug), reverse=True)

    # pages
    def _page_list(self, current: str) -> str:
        """The right-hand list of pages and sites."""
        links = [
            f'      <a href="{self.page_url(stem)}"'
            + (' aria-current="page"' if stem == current else "")
            + f">{html.escape(label)}</a>"
            for stem, label in self.cfg.pages
        ]
        links += [
            f'      <a class="ext" href="{html.escape(url)}">{html.escape(label)}</a>'
            for label, url in self.cfg.other_sites
        ]
        return (
            '\n  <nav class="side pages" aria-label="pages">\n    <div class="track">\n'
            + "\n".join(links)
            + "\n    </div>\n  </nav>"
        )

    def render(
        self, stem: str, title: str, body: str, tokens: list, styles: str
    ) -> str:
        """Fill the page template."""
        cfg = self.cfg
        name = html.escape(cfg.name)
        sections = "\n".join(
            f'      <a href="#{t["id"]}">{html.escape(html.unescape(t["name"]))}</a>'
            for t in flatten(tokens)
        )
        page = TEMPLATE.format(
            title=name if stem == "index" else f"{html.escape(title)} - {name}",
            description=(
                f'<meta name="description" content="{html.escape(cfg.description)}">'
                if cfg.description
                else ""
            ),
            theme_snippet=THEME_SNIPPET,
            styles=styles,
            preload="\n".join(
                (
                    f'<link rel="preload" href="fonts/{f}" as="font" '
                    f'type="font/woff2" crossorigin>'
                )
                for f in cfg.preload_fonts
            ),
            prefetch="",
            feed_head=(
                f'<link rel="alternate" type="application/atom+xml" '
                f'title="{name}" href="atom.xml">\n'
                f'<link rel="alternate" type="application/rss+xml" '
                f'title="{name}" href="rss.xml">'
            ),
            home=self.page_url("index"),
            address=html.escape(cfg.address),
            status=html.escape(cfg.status),
            updated=datetime.date.today().strftime("%B %Y").lower(),
            year=datetime.date.today().year,
            owner=html.escape(cfg.name),
            feed_button=(
                '<a href="atom.xml" title="Atom feed">atom</a>\n'
                '    <a href="rss.xml" title="RSS feed">rss</a>'
            ),
            sections=sections,
            body=body,
            pages=self._page_list(stem),
        )
        return external_links(page, (cfg.url, *(url for _, url in cfg.other_sites)))

    def index_body(self, posts: list[Post]) -> tuple[str, list]:
        """The post list shown on the front page."""
        src = self.content / "index.md"
        intro = (
            src.read_text(encoding="utf-8") if src.exists() else f"# {self.cfg.name}"
        )
        md = markdown.Markdown(extensions=EXTENSIONS)
        parts, tokens = [collapsible(md.convert(intro))], list(md.toc_tokens)
        for p in posts:
            parts.append(
                f'<h2 id="{p.slug}"><a '
                f'href="{self.page_url(p.slug)}">{html.escape(p.title)}</a></h2>\n'
                f"<p><em>{p.date.isoformat()}</em></p>\n{p.summary}"
            )
            tokens.append({"level": 2, "id": p.slug, "name": p.title, "children": []})
        return "\n".join(parts), tokens

    def build(self) -> None:
        """Build the whole site."""
        posts = self.posts()
        if self.out.exists():
            shutil.rmtree(self.out)
        shutil.copytree(self.static, self.out)
        css = (self.static / "style.css").read_text(encoding="utf-8")
        styles = (
            f"<style>{css}</style>"
            if self.cfg.inline_css
            else '<link rel="stylesheet" href="style.css">'
        )

        def write(stem, title, body, tokens):
            """Write one finished page."""
            (self.out / f"{stem}.html").write_text(
                self.render(stem, title, body, tokens, styles), encoding="utf-8"
            )

        write("index", self.cfg.name, *self.index_body(posts))
        for stem, label in self.cfg.pages[1:]:
            md = markdown.Markdown(extensions=EXTENSIONS)
            body = collapsible(
                md.convert((self.content / f"{stem}.md").read_text(encoding="utf-8"))
            )
            write(stem, label, body, md.toc_tokens)
        for p in posts:
            write(p.slug, p.title, collapsible(p.body), p.toc)
        self.build_feeds(posts)
        print(f"{len(posts)} posts -> {self.out.name}/ (with atom.xml, rss.xml)")
