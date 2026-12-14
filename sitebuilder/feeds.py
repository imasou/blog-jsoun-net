"""Feed generation."""

from __future__ import annotations

import datetime
import email.utils
import html
from urllib.parse import urljoin

from .posts import Post
from .posts import absolute


def rfc822(day: datetime.date) -> str:
    """A date in the form RSS expects."""
    moment = datetime.datetime(
        day.year, day.month, day.day, tzinfo=datetime.timezone.utc
    )
    return email.utils.format_datetime(moment)


class FeedMixin:
    """Methods of Site: feed generation."""

    # feeds
    def build_feeds(self, posts: list[Post]) -> None:
        """Write the Atom and RSS feeds."""
        esc = html.escape
        cfg, base = self.cfg, self.base
        newest = posts[0].date if posts else datetime.date.today()
        atom = [
            '<?xml version="1.0" encoding="utf-8"?>',
            '<feed xmlns="http://www.w3.org/2005/Atom">',
            f"  <title>{esc(cfg.name)}</title>",
            f'  <link href="{base}atom.xml" rel="self"/>',
            f'  <link href="{base}"/>',
            f"  <id>{base}</id>",
            f"  <updated>{newest}T00:00:00Z</updated>",
            f"  <author><name>{esc(cfg.name)}</name></author>",
        ]
        rss = [
            '<?xml version="1.0" encoding="utf-8"?>',
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
            "<channel>",
            f"  <title>{esc(cfg.name)}</title>",
            f"  <link>{base}</link>",
            f"  <description>{esc(cfg.description or cfg.name)}</description>",
            (
                f'  <atom:link href="{base}rss.xml" rel="self" '
                f'type="application/rss+xml"/>'
            ),
            f"  <lastBuildDate>{rfc822(newest)}</lastBuildDate>",
        ]
        for p in posts:
            url = urljoin(base, self.page_url(p.slug))
            text = esc(absolute(p.text, url))
            atom += [
                "  <entry>",
                f"    <title>{esc(p.title)}</title>",
                f'    <link href="{url}"/>',
                f"    <id>{url}</id>",
                f"    <updated>{p.date}T00:00:00Z</updated>",
                f'    <content type="html">{text}</content>',
                "  </entry>",
            ]
            rss += [
                "  <item>",
                f"    <title>{esc(p.title)}</title>",
                f"    <link>{url}</link>",
                f"    <guid>{url}</guid>",
                f"    <pubDate>{rfc822(p.date)}</pubDate>",
                f"    <description>{text}</description>",
                "  </item>",
            ]
        (self.out / "atom.xml").write_text(
            "\n".join(atom + ["</feed>"]) + "\n", encoding="utf-8"
        )
        (self.out / "rss.xml").write_text(
            "\n".join(rss + ["</channel>", "</rss>"]) + "\n", encoding="utf-8"
        )
