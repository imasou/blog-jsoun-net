"""Tests for build.py. Run with:  python3 -m unittest discover -s tests -v"""

import contextlib
import io
import pathlib
import sys
import tempfile
import unittest
import xml.dom.minidom

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
# noqa: E402
import build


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

    def test_feeds_parse_and_use_absolute_links(self):
        out = self.build(clean_urls=True)
        for name, tag in (("atom.xml", "entry"), ("rss.xml", "item")):
            doc = xml.dom.minidom.parse(str(out / name))
            self.assertEqual(len(doc.getElementsByTagName(tag)), 2)
            text = (out / name).read_text()
            self.assertIn("https://b.test/new", text)
            self.assertIn("https://b.test/pic.png", text)
            self.assertIn("https://b.test/new#part", text)

    def test_bad_names_stop_the_build(self):
        self.post("2026-01-01-index", "# clash")
        with self.assertRaises(SystemExit):
            self.build()


if __name__ == "__main__":
    unittest.main()
