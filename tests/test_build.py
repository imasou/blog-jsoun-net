"""Tests for build.py. Run with:  python3 -m unittest discover -s tests -v"""

import base64
import contextlib
import datetime
import hashlib
import io
import pathlib
import sys
import tempfile
import unittest
import xml.dom.minidom

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
# noqa: E402
import build

# noqa: E402
from sitebuilder.posts import load_post

# noqa: E402
from sitebuilder.template import THEME_SNIPPET


class BlogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        (self.root / "content" / "posts").mkdir(parents=True)
        (self.root / "static").mkdir()
        (self.root / "static" / "style.css").write_text("body{}")
        (self.root / "site.toml").write_text(
            'name = "T & co"\nurl = "https://b.test/"\n'
        )
        self.post("2026-01-02-old", "# old <one>\n\nfirst")
        self.post(
            "2026-03-04-new",
            "# new & shiny\n\n> short\n\n![pic](pic.png) [part](#part)\n\n## part\n\nx",
        )
        self.post("_2026-05-05-draft", "# secret")

    def post(self, stem, text):
        (self.root / "content" / "posts" / f"{stem}.md").write_text(text)

    def build(self, **kw):
        with contextlib.redirect_stdout(io.StringIO()):
            build.Site(self.root, **kw).build()
        return self.root / "public"

    def test_pages_and_order(self):
        out = self.build()
        index = (out / "index.html").read_text()
        self.assertLess(index.index("new.html"), index.index("old.html"))
        self.assertTrue((out / "new.html").exists())
        self.assertNotIn("secret", index)
        self.assertIn(f"© {datetime.date.today().year} T &amp; co</span>", index)

    def test_feeds_parse_and_use_absolute_links(self):
        out = self.build(clean_urls=True)
        for name, tag in (("atom.xml", "entry"), ("rss.xml", "item")):
            doc = xml.dom.minidom.parse(str(out / name))
            self.assertEqual(len(doc.getElementsByTagName(tag)), 2)
            text = (out / name).read_text()
            self.assertIn("https://b.test/new", text)
            self.assertIn("https://b.test/pic.png", text)
            self.assertIn("https://b.test/new#part", text)

    def test_drafts_are_not_built(self):
        out = self.build()
        self.assertFalse((out / "draft.html").exists())
        self.assertNotIn("secret", (out / "atom.xml").read_text())

    def test_post_date_and_summary(self):
        new = load_post(self.root / "content" / "posts" / "2026-03-04-new.md")
        self.assertEqual((new.date.isoformat(), new.slug), ("2026-03-04", "new"))
        self.assertEqual(new.summary, "<p>short</p>")
        self.assertNotIn("<h1", new.text)

    def test_post_without_title_or_real_date_stops_the_build(self):
        self.post("2026-01-03-plain", "no title")
        with self.assertRaises(SystemExit):
            self.build()
        self.post("2026-13-01-plain", "# title")
        with self.assertRaises((SystemExit, ValueError)):
            self.build()

    def test_feed_dates_and_ids(self):
        out = self.build()
        atom = (out / "atom.xml").read_text()
        self.assertIn("<updated>2026-03-04T00:00:00Z</updated>", atom)
        self.assertIn("<id>https://b.test/new.html</id>", atom)
        rss = (out / "rss.xml").read_text()
        self.assertIn("Wed, 04 Mar 2026 00:00:00 +0000", rss)

    def test_policy_allows_the_theme_script(self):
        digest = hashlib.sha256(THEME_SNIPPET.encode()).digest()
        headers = pathlib.Path(__file__).resolve().parents[1] / "static" / "_headers"
        allowed = f"'sha256-{base64.b64encode(digest).decode()}'"
        self.assertIn(allowed, headers.read_text(encoding="utf-8"))

    def test_bad_names_stop_the_build(self):
        self.post("2026-01-01-index", "# clash")
        with self.assertRaises(SystemExit):
            self.build()


if __name__ == "__main__":
    unittest.main()
