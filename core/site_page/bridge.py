"""Runs a game's own local server without a network, so that its page can talk to it inside one browser tab.

`core/site.py` imports this to record a page, and `worker.js` runs the same file in the browser with Pyodide.
"""

from __future__ import annotations

import importlib
import io
import random
import socketserver
import sys
from collections.abc import Sequence
from http.server import HTTPServer
from typing import Any
from unittest import mock

HOST = "127.0.0.1"
PORT = 8000
FIRST_GAME = 1


class _Socket:
    """The one request that a handler reads, and the answer that it writes."""

    def __init__(self, request: bytes) -> None:
        self._request = request
        self.answer = b""

    def makefile(self, *args: object, **options: object) -> io.BytesIO:
        return io.BytesIO(self._request)

    def sendall(self, data: bytes) -> None:
        self.answer += bytes(data)

    def settimeout(self, seconds: float | None) -> None:
        """Nothing here can wait."""


def _without_a_port(self: Any, address: tuple[str, int], handler: Any, *args: object) -> None:
    socketserver.BaseServer.__init__(self, (HOST, PORT), handler)
    self.server_name, self.server_port = HOST, PORT


def start(folders: Sequence[str], module: str, server: str) -> HTTPServer:
    """`server` is the class in `module` that the game's own command line starts.

    The first game is the same for everybody, so that the site can show it before Python is there.
    """
    sys.path[:0] = [folder for folder in folders if folder not in sys.path]
    with mock.patch.object(socketserver.TCPServer, "__init__", _without_a_port):
        start_new = getattr(importlib.import_module(module), server)
        random.seed(FIRST_GAME)
        made = start_new(PORT)
        random.seed()
    assert isinstance(made, HTTPServer)
    return made


def ask(server: HTTPServer, method: str, path: str, body: str = "") -> tuple[int, str, bytes]:
    """The status, the content type and the body of the answer."""
    data = body.encode()
    head = f"{method} {path} HTTP/1.0\r\nHost: {HOST}:{PORT}\r\nContent-Length: {len(data)}\r\n\r\n"
    connection: Any = _Socket(head.encode() + data)
    server.RequestHandlerClass(connection, (HOST, 0), server)
    top, _, content = connection.answer.partition(b"\r\n\r\n")
    first, *lines = top.decode("latin-1").split("\r\n")
    headers = {name.lower(): value for name, _, value in (line.partition(": ") for line in lines)}
    return int(first.split()[1]), headers.get("content-type", ""), content
