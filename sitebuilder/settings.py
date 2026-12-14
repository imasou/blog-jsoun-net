"""Settings read from site.toml."""

from __future__ import annotations

import pathlib
from dataclasses import dataclass
from dataclasses import field

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib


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

    SIMPLE = (
        "name",
        "description",
        "address",
        "status",
        "url",
        "inline_css",
        "preload_fonts",
    )

    @classmethod
    def load(cls, path: pathlib.Path) -> "Config":
        """Read the settings file over the defaults."""
        cfg = cls()
        data = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        unknown = set(data) - set(cls.SIMPLE) - {"other_sites", "pages"}
        if unknown:
            raise SystemExit(
                f"site.toml: unknown setting(s): {', '.join(sorted(unknown))}"
            )
        for key in cls.SIMPLE:
            if key in data:
                setattr(cfg, key, data[key])
        cfg.other_sites = [(s["label"], s["url"]) for s in data.get("other_sites", [])]
        if data.get("pages"):
            cfg.pages = [(p["file"], p.get("label", p["file"])) for p in data["pages"]]
        if not cfg.pages or cfg.pages[0][0] != "index":
            raise SystemExit(
                'site.toml: the first [[pages]] entry must be file = "index"'
            )
        return cfg
