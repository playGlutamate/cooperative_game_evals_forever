"""Watch a carrot learn to heal. `python learning_page.py FOLDER` follows the training in that folder.

`core.cli train grow_a_carrot` starts it like that. Instead of a folder it also takes a file of 3,136 numbers,
and shows that net.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build import page
from evercarrot.field import ONE
from trial import MARK, read

HOST = "127.0.0.1"
NOTE = (
    "Every carrot grows from one cell, and all its cells follow the same small net. Early nets do not know "
    "when to stop, or leave the hole. Click a carrot: all rounds are bitten at the same place."
)


def whole(numbers: list[float]) -> list[int]:
    """As the field counts them."""
    return [max(-8 * ONE, min(8 * ONE, math.floor(n * ONE + 0.5))) for n in numbers]


def rounds_of(folder: Path, after: int) -> list[dict[str, Any]]:
    file = folder / "rounds.jsonl"
    lines = file.read_text(encoding="utf-8").splitlines()[after:] if file.is_file() else []
    told = [json.loads(line) for line in lines]
    return [{k: v for k, v in line.items() if k != "net"} | {"whole": whole(line["net"])} for line in told]


class LearningServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, source: Path, port: int) -> None:
        self.source = source
        if source.suffix == ".json":
            pot = {
                "name": source.name,
                "net": whole(read(source)),
                "seed": 1,
                "bite": {"x": 9, "y": 9, "radius": 5},
            }
            self.text = page("One net, one carrot", "Click it to bite it.", pots=[pot], mark=MARK)
        else:
            self.text = page("A carrot learns to heal", NOTE, mark=MARK)
        super().__init__((HOST, port), Handler)
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}


class Handler(BaseHTTPRequestHandler):
    server: LearningServer
    timeout = 10

    def do_GET(self) -> None:
        asked = urlsplit(self.path)
        if self.headers.get("Host") not in self.server.hosts:
            self._send(HTTPStatus.FORBIDDEN, "text/plain", b"only this machine may use this server")
        elif asked.path == "/":
            self._send(HTTPStatus.OK, "text/html; charset=utf-8", self.server.text.encode())
        elif asked.path == "/rounds":
            after = parse_qs(asked.query).get("after", ["0"])[0]
            told = rounds_of(self.server.source, int(after) if after.isdecimal() else 0)
            self._send(HTTPStatus.OK, "application/json", json.dumps(told).encode())
        else:
            self._send(HTTPStatus.NOT_FOUND, "text/plain", b"not found")

    def _send(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a line per question is noise."""


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("source", type=Path, help="the folder of a training, or a file of 3,136 numbers")
    parser.add_argument("--port", type=int, default=0, help="default: any free port")
    args = parser.parse_args()
    try:
        server = LearningServer(args.source, args.port)
    except (ValueError, OSError, OverflowError) as error:
        sys.exit(str(error))
    with server:
        print(f"Watch it at http://{HOST}:{server.server_port}/ (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
