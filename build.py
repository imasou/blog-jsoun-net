#!/usr/bin/env python3
"""Blog builder: content/posts/*.md + content/*.md + static/ -> public/, with Atom and
RSS feeds.

    python3 build.py                  build into public/
    python3 build.py --serve          build, then serve public/ at http://localhost:8000
    python3 build.py --clean-urls     links like /post instead of post.html (or set
    CLEAN_URLS=1)

A post is content/posts/YYYY-MM-DD-slug.md: a '# title' line, an optional '> summary',
then the text.
Files starting with _ are drafts and are not built. Settings live in site.toml.
"""

from __future__ import annotations

import argparse
import os

from sitebuilder.settings import Config
from sitebuilder.site import Site
from sitebuilder.posts import Post
from sitebuilder.server import serve

__all__ = ["Config", "Post", "Site", "main", "serve"]

__all__ = ["Config", "Post", "Site", "main", "serve"]


def main(argv: list[str] | None = None) -> None:
    """Run the command line."""
    ap = argparse.ArgumentParser(description="Build the static site into public/.")
    ap.add_argument(
        "--serve", action="store_true", help="serve public/ locally after building"
    )
    ap.add_argument(
        "--port", type=int, default=8000, help="port for --serve (default 8000)"
    )
    ap.add_argument(
        "--clean-urls",
        action="store_true",
        help="use /notes instead of notes.html (also enabled by CLEAN_URLS=1)",
    )
    args = ap.parse_args(argv)
    site = Site(clean_urls=args.clean_urls or os.environ.get("CLEAN_URLS") == "1")
    site.build()
    if args.serve:
        serve(site.out, args.port)


if __name__ == "__main__":
    main()
