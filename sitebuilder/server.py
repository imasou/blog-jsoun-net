"""Local preview server."""

from __future__ import annotations

import functools
import http.server
import os
import pathlib


class Handler(http.server.SimpleHTTPRequestHandler):
    """Static file server that also answers /notes with notes.html, like most static
    hosts do."""

    def translate_path(self, path: str) -> str:
        """Serve /page from page.html."""
        p = super().translate_path(path)
        if not os.path.exists(p) and os.path.exists(p + ".html"):
            return p + ".html"
        return p


def serve(directory: pathlib.Path, port: int) -> None:
    """Serve a folder on localhost."""
    handler = functools.partial(Handler, directory=str(directory))
    print(f"serving http://localhost:{port} (Ctrl-C to stop)")
    try:
        http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()
    except KeyboardInterrupt:
        pass
