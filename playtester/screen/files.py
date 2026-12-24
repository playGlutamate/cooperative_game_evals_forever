"""Serves a folder with a web build to the browser, the way a good web server would."""

from __future__ import annotations

import http.server
import threading
from functools import partial
from pathlib import Path

_PACKED = {".gz": "gzip", ".br": "br"}
_TYPES = {
    ".wasm": "application/wasm",
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".json": "application/json",
    ".data": "application/octet-stream",
    ".pck": "application/octet-stream",
}


class _Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {  # noqa: RUF012
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        **_TYPES,
    }

    def guess_type(self, path: object) -> str:
        """A Unity build holds files such as game.wasm.br: the type is that of the inner name."""
        name = Path(str(path))
        return super().guess_type(str(name.with_suffix("")) if name.suffix in _PACKED else str(name))

    def end_headers(self) -> None:
        encoding = _PACKED.get(Path(self.path.partition("?")[0]).suffix)
        if encoding:
            self.send_header("Content-Encoding", encoding)
        self.send_header("Cache-Control", "no-store")
        # Builds with threads, such as those of Godot, need a page that is cut off from others.
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "credentialless")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


class FileServer:
    """A server for this machine only, on a free port."""

    def __init__(self, folder: Path) -> None:
        handler = partial(_Handler, directory=str(folder))
        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._server.daemon_threads = True
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        self.address = f"http://127.0.0.1:{self._server.server_address[1]}"

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
