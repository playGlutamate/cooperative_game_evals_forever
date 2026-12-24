"""Watch a walker learn while it trains: the page of `core.cli train wickerwood`.

    python3 watch_training.py FOLDER --port 8000

FOLDER is what ../../reference_bot/train_walker.py writes. This page only reads it, so it can be opened at any
time: before the first line, in the middle, or long after the end. A walk that somebody wants to see is walked
again, pick by pick, with the weights that it was walked with.
"""

from __future__ import annotations

import argparse
import json
import re
import secrets
import sys
import time
import zlib
from functools import lru_cache
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

WEB = Path(__file__).resolve().parent
sys.path[:0] = [str(p) for p in (WEB, WEB.parents[1] / "reference_bot") if str(p) not in sys.path]

from server import HOST, Handler  # noqa: E402
from train_walker import SCHEMA, mind_of, wood_of  # noqa: E402
from view import book  # noqa: E402
from walk_page import POLICY, build_page  # noqa: E402
from wickerwood.cards import FOES  # noqa: E402
from wickerwood.walk import pack, played  # noqa: E402
from wood_learner import Lessons, walk  # noqa: E402

type Json = dict[str, Any]


class Training:
    """The folder of one training, read only. The trainer may be writing in it at the same time."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder.resolve()
        self._mark = secrets.token_hex(4)  # so that a page left open notices another server on the same port

    def news(self, after: int = 0, run: str = "") -> Json:
        """The lines after a place in the file. All of them if it is gone or another training has begun."""
        path = self.folder / "rounds.jsonl"
        try:
            with path.open("rb") as file:
                everything, age = file.read(), time.time() - path.stat().st_mtime
        except FileNotFoundError:
            everything, age = b"", 0.0
        whole = everything[: everything.rfind(b"\n") + 1]  # the last line may still be on its way
        now = f"{self._mark}-{zlib.crc32(whole[: whole.find(b'\n') + 1]):x}" if whole else ""
        if run != now or not 0 <= after <= len(whole) or whole[after - 1 : after] not in (b"", b"\n"):
            after = 0
        lines = [json.loads(line) for line in whole[after:].splitlines()]
        if after == 0 and lines and lines[0].get("schema") != SCHEMA:
            raise ValueError(f"{path} is not {SCHEMA}")
        for line in lines:
            line.pop("seed", None)  # it would give away the order of the cards
        return {"run": now, "from": after, "next": len(whole), "age": round(age, 1), "lines": lines}

    def seed(self) -> int:
        with (self.folder / "rounds.jsonl").open(encoding="utf-8") as file:
            return int(json.loads(file.readline())["seed"])

    def walk(self, number: int, place: int) -> str:
        """The page of one walk of a round, walked again."""
        if number < 1 or not 0 <= place < 10_000:
            raise ValueError("there is no such walk")
        return walk_again(self.folder, self.seed(), number, place)


@lru_cache(maxsize=8)
def walk_again(folder: Path, seed: int, number: int, place: int) -> str:
    wood = wood_of(seed, number, place)
    picks = walk(wood, mind_of(folder, number - 1), Lessons()).picks
    return build_page(pack(played(wood, picks)), f"Walk {place + 1} of round {number}")


def page() -> str:
    """The page with its styles, its scripts and the words of every card inside."""

    def read(name: str) -> str:
        return (WEB / name).read_text(encoding="utf-8")

    policy = POLICY.replace("default-src 'none'", "default-src 'none'; connect-src 'self'; frame-src 'self'")
    told = book() | {"foes": {kind: foe.name for kind, foe in FOES.items()}}
    del told["rules"]
    data = f'<script type="application/json" id="book">{json.dumps(told).replace("<", "\\u003c")}</script>'
    text = read("watch_training.html").replace("<head>", f"<head>\n{policy}", 1)
    text = re.sub(
        r'<link rel="stylesheet" href="([\w.]+)">', lambda m: f"<style>\n{read(m[1])}</style>", text
    )
    text = text.replace("<script src=", f"{data}\n<script src=", 1)
    return re.sub(r'<script src="([\w.]+)"></script>', lambda m: f"<script>\n{read(m[1])}</script>", text)


class TrainingServer(ThreadingHTTPServer):
    """Listens on this machine only."""

    daemon_threads = True

    def __init__(self, folder: Path, port: int) -> None:
        super().__init__((HOST, port), TrainingHandler)
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}
        self.training = Training(folder)
        self.url = f"http://{HOST}:{self.server_port}"


class TrainingHandler(Handler):
    server: TrainingServer  # type: ignore[assignment]
    policy = None  # each page brings its own

    def do_GET(self) -> None:
        if not self._is_local():
            return
        asked, training = urlsplit(self.path), self.server.training
        query = {name: values[0] for name, values in parse_qs(asked.query).items()}
        try:
            if asked.path == "/":
                self._send(HTTPStatus.OK, "text/html; charset=utf-8", page().encode())
            elif asked.path == "/news":
                self._send_json(training.news(int(query.get("after", 0)), query.get("run", "")))
            elif asked.path == "/walk":
                text = training.walk(int(query["round"]), int(query["walk"]))
                self._send(HTTPStatus.OK, "text/html; charset=utf-8", text.encode())
            else:
                self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
        except ConnectionError:
            pass  # somebody closed the walk before it had come
        except (ValueError, KeyError, TypeError, OSError) as error:
            self._send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)

    def do_POST(self) -> None:
        self.close_connection = True
        self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("folder", type=Path, help="the folder that the trainer writes")
    parser.add_argument("--port", type=int, default=0, help="default: any free port")
    args = parser.parse_args()
    try:
        server = TrainingServer(args.folder, args.port)
    except (OSError, OverflowError) as error:
        sys.exit(f"cannot use port {args.port}: {error}. Try another with --port.")
    print(f"The page of the training is {server.url}", flush=True)
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
