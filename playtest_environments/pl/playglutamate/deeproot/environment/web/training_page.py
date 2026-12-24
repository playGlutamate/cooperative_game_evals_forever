"""Watch a bot learn while it trains: the page of `core.cli train deeproot`.

    python3 training_page.py FOLDER --port 8000        # serves the page until it is stopped
    python3 training_page.py FOLDER --html page.html   # one file to keep or share

FOLDER is what the trainer writes; ../../reference_bot/TRAINING.md describes it. This page only reads it, so
it can be opened at any time: before the first line, in the middle, or long after the end.
"""

from __future__ import annotations

import argparse
import gzip
import json
import secrets
import sys
import time
import zlib
from collections import Counter
from functools import lru_cache
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

WEB = Path(__file__).resolve().parent
sys.path[:0] = [str(folder) for folder in (WEB, WEB.parent, WEB.parents[5]) if str(folder) not in sys.path]

from deeproot.blocks import LAYER, MILESTONES, PALETTE, ROW, SX, SY, SZ  # noqa: E402
from deeproot.engine import Game  # noqa: E402
from film_page import POLICY, assemble, pack  # noqa: E402
from live import HOST, LocalHandler, LocalServer  # noqa: E402

SCHEMA = "deeproot-training/1"


class Training:
    """The folder of one training, read only. The trainer may be writing in it at the same time."""

    schema = SCHEMA

    def __init__(self, folder: Path) -> None:
        self.folder = folder.resolve()
        self._mark = secrets.token_hex(4)  # so that a page left open notices another server on the same port

    def news(self, after: int = 0, run: str = "") -> dict[str, Any]:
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
        if after == 0 and lines and lines[0].get("schema") != self.schema:
            raise ValueError(f"{path} is not {self.schema}")
        return {"run": now, "from": after, "next": len(whole), "age": round(age, 1), "lines": lines}

    def film(self, which: int | str) -> bytes | None:
        """The film of a round, or of the first time that a milestone was reached, gzipped."""
        for line in self.news()["lines"]:
            if (line["kind"], line.get("round")) == ("round", which) or (
                line["kind"] == "first" and line["name"] == which
            ):
                path = (self.folder / line["film"]["file"]).resolve()
                if path.is_relative_to(self.folder) and path.is_file():
                    return gzip.compress(path.read_bytes(), 5, mtime=0)
        return None


@lru_cache(maxsize=4)
def side_view(seed: int) -> dict[str, Any]:
    """A world seen from the south, as if one could look through it.

    For each place from west to east and from the ground up: the block that most of the rows behind it have
    there, and in how many of the rows it is open.
    """
    world = Game(seed)
    blocks: list[int] = []
    opened: list[int] = []
    for y in range(SY):
        for x in range(SX):
            row = Counter(world.blocks[y * LAYER + z * ROW + x] for z in range(SZ))
            opened.append(row.pop(0, 0))
            blocks.append(row.most_common(1)[0][0] if row else 0)
    high = [round(sum(world.world.heights[z * ROW + x] for z in range(SZ)) / SZ) for x in range(SX)]
    return {"size": [SX, SY, SZ], "palette": list(PALETTE), "blocks": blocks, "open": opened, "high": high}


def live_page() -> str:
    policy = POLICY.replace("default-src 'none'", "default-src 'none'; connect-src 'self'")
    return assemble("", policy, "training.html")


def best_life(lines: list[dict[str, Any]]) -> int | str | None:
    """Which film the page ends with, for `Training.film`. `bestLife` in ending.js chooses in the same way."""
    films = [
        (line["film"].get("milestones", 0), line["round"], line["film"])
        for line in lines
        if line["kind"] == "round"
    ]
    if not films:
        return None
    _, number, film = max(films, key=lambda one: one[:2])
    bloom = any(line["kind"] == "first" and line["name"] == "bloom" for line in lines)
    return "bloom" if bloom and not film.get("won") else number


def page_of(folder: Path) -> str:
    """One file with the whole training up to now, and the films of the first, the last and the best life."""
    training = Training(folder)
    lines = training.news()["lines"]
    if not lines:
        raise ValueError(f"{folder} holds no training")
    for line in lines:
        line.pop("further", None)  # it may name a folder of the machine where this was trained
    rounds = [line["round"] for line in lines if line["kind"] == "round"]
    wanted = {*rounds[:1], *rounds[-1:], *([best_life(lines)] if rounds else [])}
    films = {which: training.film(which) for which in wanted if which is not None}
    told = json.dumps({"lines": lines, "films": {n: pack(film) for n, film in films.items() if film}})
    data = f'<script type="application/json" id="training-data">{told.replace("<", "\\u003c")}</script>'
    return assemble(data, page_name="training.html")


class TrainingServer(LocalServer):
    def __init__(self, folder: Path, port: int) -> None:
        super().__init__(port, Handler)
        self.training = Training(folder)
        self.url = f"http://{HOST}:{self.server_port}"


class Handler(LocalHandler):
    server: TrainingServer

    def do_GET(self) -> None:
        if not self._is_local():
            return
        asked, training = urlsplit(self.path), self.server.training
        what, _, rest = asked.path.strip("/").partition("/")
        try:
            if not what:
                self._send(HTTPStatus.OK, "text/html; charset=utf-8", live_page().encode())
                return
            if what == "news":
                query = parse_qs(asked.query)
                after, run = query.get("after", ["0"])[0], query.get("run", [""])[0]
                self._send_json(training.news(int(after), run))
                return
            if what == "world":
                self._send_json(side_view(int(rest)))
                return
            film = training.film(rest if rest in MILESTONES else int(rest)) if what == "film" else None
        except (ValueError, KeyError, TypeError, OSError) as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
            return
        if film is None:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")
        else:
            self._send(HTTPStatus.OK, "application/gzip", film)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("folder", type=Path, help="the folder that the trainer writes")
    parser.add_argument("--port", type=int, default=0, help="default: any free port")
    parser.add_argument("--html", type=Path, help="write one file instead")
    args = parser.parse_args()
    if args.html:
        args.html.write_text(page_of(args.folder), encoding="utf-8")
        print(f"wrote {args.html} ({args.html.stat().st_size / 1e6:.1f} MB)")
        return
    server = TrainingServer(args.folder, args.port)
    print(f"The page of the training is {server.url}", flush=True)
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
