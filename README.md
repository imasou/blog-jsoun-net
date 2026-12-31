# Blog

The source of [blog.jsoun.net](https://blog.jsoun.net/): a small, fast blog written in Markdown. A single Python script
turns posts into plain HTML with Atom and RSS feeds. There are no frameworks, no trackers and no third-party requests.

**Features**

- One Markdown file per post, listed newest first
- Atom (`atom.xml`) and RSS (`rss.xml`) feeds carrying the full text
- Drafts: files starting with `_` are not built
- Dark and light themes, collapsible sections and floating side lists, as on the main site
- Works without JavaScript; fonts are bundled

## Quick start

```sh
pip install -r requirements.txt
python3 build.py --serve       # builds into public/ and serves http://localhost:8000
```

## How it is organised

```
content/index.md  heading and intro above the post list
content/posts/    one file per post
static/           copied as-is: style.css, site.js, fonts/, _headers
templates/        page.html, the page skeleton
sitebuilder/      the builder, a Python package:
  settings.py     reads site.toml
  posts.py        reads posts
  markup.py       small HTML helpers
  feeds.py        Atom and RSS
  site.py         builds every page
  server.py       local preview server
  template.py     loads the page skeleton
build.py          command line entry point
site.toml         settings
tests/            builder tests
public/           generated output (git-ignored)
```

## Maintaining

- A new post is one file in `content/posts/`.
- A change to how pages are built goes in the matching file in `sitebuilder/`, with a test in `tests/`.
- `static/style.css` and `static/site.js` are copies of the main site's: copy a change to both.

Before committing, install the tools once with `pip install -r requirements-dev.txt` (Node is needed for `npx`), then run:

```sh
black .
ruff check .
npx --yes eslint@9.17.0 .
npx --yes -p typescript@5.7.2 tsc -p .
python3 -m unittest discover -s tests
npx --yes prettier@3.3.3 --write "static/**/*.{js,css,html}"
```

Python follows PEP 8 as formatted by `black`; JavaScript and CSS are formatted by Prettier. Keep functions under 60 lines and leave no linter warnings. CI runs the same checks on pull requests and on pushes to `main`.

`static/site.js` stays plain JavaScript with no build step. It starts with `// @ts-check` and uses JSDoc types, which `tsc -p .` checks (see `tsconfig.json`).

## Writing a post

Create `content/posts/YYYY-MM-DD-slug.md` (lowercase letters, digits and hyphens in the slug):

```md
# title

> short summary for the list

the article
```

The date comes from the file name and the page is `slug.html`. Put images in `static/` and write `![alt](image.png)`.
The feeds turn relative links and images into full addresses.

## Configuration

| setting | meaning |
| --- | --- |
| `name` | used in page titles and the feeds |
| `description` | meta description and RSS channel description |
| `address` | the large text in the top bar |
| `status` | text beside the address, followed by the build month and year |
| `url` | public address of the site; the feeds build their links from it |
| `inline_css` | copy `style.css` into every page |
| `preload_fonts` | font files in `static/fonts/` fetched early |
| `[[other_sites]]` | links in the right-hand list: `label` and `url` |
| `[[pages]]` | pages besides posts (`content/<file>.md`). The first must be `index` |

## Building

```sh
python3 build.py                 # build into public/
python3 build.py --clean-urls    # links like /hello instead of hello.html (or set CLEAN_URLS=1)
python3 build.py --serve --port 9000
```

## Deploying

The output is plain files in `public/`. On Cloudflare Pages:

| setting | value |
| --- | --- |
| Framework preset | None |
| Build command | `pip install -r requirements.txt && python3 build.py --clean-urls` |
| Build output directory | `public` |

Add the subdomain under **Custom domains**. Keep `--clean-urls` once people subscribe: post addresses are the feed
entry ids, so changing them makes old posts show up as new.

## Privacy

The site makes no requests to third parties. The only thing stored in the visitor's browser is the light/dark choice.

## Licences and credits

- The code is under the [MIT License](LICENSE). The content (`content/`) is not: all rights are reserved.
- Built from the [static website template](https://github.com/imasou/static-website-template). `build.py` is adapted from it.
- Fonts in `static/fonts/` are [IM Fell English](https://fonts.google.com/specimen/IM+Fell+English)
  and [JetBrains Mono](https://www.jetbrains.com/lp/mono/), both under the SIL Open Font License 1.1.
  Their licence texts sit beside the font files and must stay with them.
- Markdown conversion uses [Python-Markdown](https://python-markdown.github.io/) (BSD licence).
