"""The page template and theme script."""

from __future__ import annotations


from .paths import ROOT


# It also tells the browser which colour scheme to use for its own default background.
THEME_SNIPPET = (
    'document.documentElement.classList.add("js");'
    'try{var t=localStorage.getItem("theme");'
    'if(t==="light"||t==="dark"){document.documentElement.dataset.theme=t;'
    'document.querySelector("meta[name=color-scheme]").content=t}}catch(e){}'
)

# The page skeleton is kept as HTML in templates/
TEMPLATE = (ROOT / "templates" / "page.html").read_text(encoding="utf-8")
