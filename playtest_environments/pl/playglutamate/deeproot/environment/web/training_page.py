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
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

WEB = Path(__file__).resolve().parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from film_page import POLICY, assemble, pack  # noqa: E402
from live import HOST, LocalHandler, LocalServer  # noqa: E402

SCHEMA = "deeproot-training/1"
AGAIN = "uv run python -m core.cli train deeproot"
RUNS = WEB.parents[5] / "runs"  # where `core.cli train` writes, unless it is told another folder


class Training:
    """The folder of one training, read only. The trainer may be writing in it at the same time."""

    schema, again, name = SCHEMA, AGAIN, "deeproot-training"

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
        news = {"run": now, "from": after, "next": len(whole), "age": round(age, 1), "lines": lines}
        return news | {"command": self.command()}

    def command(self) -> str:
        """What trains the bot of this folder further, without the number of rounds."""
        if self.folder.parent == RUNS and self.folder.name.startswith(self.name):
            return self.again
        return f'{self.again} --out "{self.folder}"'

    def film(self, number: int) -> bytes | None:
        """The film of a round, gzipped."""
        for line in self.news()["lines"]:
            if line["kind"] == "round" and line["round"] == number:
                path = (self.folder / line["film"]["file"]).resolve()
                if path.is_relative_to(self.folder) and path.is_file():
                    return gzip.compress(path.read_bytes(), 5, mtime=0)
        return None


def live_page() -> str:
    policy = POLICY.replace("default-src 'none'", "default-src 'none'; connect-src 'self'")
    return assemble("", policy, "training.html")


def page_of(folder: Path) -> str:
    """One file with the whole training up to now, and the films of the first and the last round."""
    training = Training(folder)
    lines = training.news()["lines"]
    if not lines:
        raise ValueError(f"{folder} holds no training")
    rounds = [line["round"] for line in lines if line["kind"] == "round"]
    films = {number: training.film(number) for number in {*rounds[:1], *rounds[-1:]}}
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
            film = training.film(int(rest)) if what == "film" else None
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
