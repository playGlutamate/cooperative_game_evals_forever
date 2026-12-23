"""See a worm crawl beside the first one of its training. `python crawl_page.py numbers.json` opens a browser.

The argument is any file of 109 numbers, or the folder of a training, which the page then follows:
`core.cli train teach_a_worm` starts it like that. Every life on the page is lived by ../task/shared/crawl.py
when the page asks for it. No motion is made up.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import threading
import webbrowser
from functools import lru_cache
from http import HTTPStatus
from pathlib import Path
from statistics import fmean
from typing import Any
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
sys.path[:0] = [
    str(TASK.parents[1] / "environment" / "web"),
    str(TASK / "task" / "shared"),
    str(TASK / "training"),
]

from crawl import NUMBERS, crawl, shape  # noqa: E402
from film_page import POLICY, assemble  # noqa: E402
from live import HOST, LocalHandler, LocalServer  # noqa: E402
from train_and_watch import CHECKS, SCHEMA, dice  # noqa: E402
from training_page import Training  # noqa: E402

type Json = dict[str, Any]


class WormTraining(Training):
    """The folder of `../training/train_and_watch.py`."""

    schema, name = SCHEMA, "teach_a_worm-training"
    again = "uv run python -m core.cli train teach_a_worm"


class OneWorm:
    """A file of numbers, told as if it were a training of one round. Read again when it has changed."""

    def __init__(self, file: Path) -> None:
        self.file, self.changed, self.told = file, 0.0, {}
        self.news()

    def news(self, after: int = 0, run: str = "") -> Json:
        changed = self.file.stat().st_mtime
        if changed != self.changed:
            worms = [dice(0), read_numbers(self.file)]
            self.changed, self.told = (
                changed,
                {"run": str(changed), "from": 0, "next": 1, "file": self.file.name},
            )
            start = {"kind": "start", "schema": SCHEMA, "rounds": 1, "checks": [CHECKS[0], CHECKS[-1]]}
            self.told["lines"] = [start] + [
                {
                    "kind": "round",
                    "round": number,
                    "numbers": worm,
                    "score": round(fmean(crawl(worm, seed) for seed in CHECKS), 3),
                }
                for number, worm in enumerate(worms)
            ]
        known = run == self.told["run"] and after == 1
        return self.told | {"lines": [] if known else self.told["lines"], "from": 1 if known else 0, "age": 0}


def read_numbers(file: Path) -> list[float]:
    numbers = json.loads(file.read_text(encoding="utf-8"))
    if not (
        isinstance(numbers, list)
        and len(numbers) == NUMBERS
        and all(type(n) in (int, float) and math.isfinite(n) for n in numbers)
    ):
        raise ValueError(f"{file} is not a list of {NUMBERS} numbers")
    return [float(n) for n in numbers]


@lru_cache(maxsize=32)
def life(worm: tuple[float, ...], seed: int) -> Json:
    """One life, step by step, in the form that the grader keeps for the page of an attempt."""
    track: list[Any] = []
    crawl(worm, seed, track)
    steps = [
        {
            "body": [[round(x, 2), round(y, 2)] for x, y in shape(*step[:4])],
            "food": [round(step[4], 2), round(step[5], 2)],
            "eaten": step[6],
        }
        for step in track
    ]
    return {"limp": track[0][7], "steps": steps}


def page() -> str:
    policy = POLICY.replace("default-src 'none'", "default-src 'none'; connect-src 'self'")
    return assemble("", policy, str(HERE / "crawl.html"))


class CrawlServer(LocalServer):
    def __init__(self, source: WormTraining | OneWorm, port: int) -> None:
        super().__init__(port, Handler)
        self.source = source
        self.url = f"http://{HOST}:{self.server_port}"

    def lives(self, seed: int, number: int) -> Json:
        """The same life for the first worm and for the one of a round."""
        rounds = {line["round"]: line for line in self.source.news()["lines"] if line["kind"] == "round"}
        return {"seed": seed, "worms": [life(tuple(rounds[n]["numbers"]), seed) for n in (0, number)]}


class Handler(LocalHandler):
    server: CrawlServer

    def do_GET(self) -> None:
        if not self._is_local():
            return
        asked = urlsplit(self.path)
        query = {name: values[0] for name, values in parse_qs(asked.query).items()}
        try:
            if asked.path == "/":
                self._send(HTTPStatus.OK, "text/html; charset=utf-8", page().encode())
            elif asked.path == "/news":
                self._send_json(self.server.source.news(int(query.get("after", 0)), query.get("run", "")))
            elif asked.path == "/lives":
                self._send_json(self.server.lives(int(query["seed"]), int(query["round"])))
            else:
                self._send_error(HTTPStatus.NOT_FOUND, "not found")
        except (ValueError, KeyError, TypeError, OSError) as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("worm", type=Path, help="a file of 109 numbers, or the folder of a training")
    parser.add_argument("--port", type=int, default=0, help="default: any free port")
    parser.add_argument("--no-open", action="store_true", help="do not open a browser")
    args = parser.parse_args()
    try:
        source = OneWorm(args.worm) if args.worm.is_file() else None
        if source is None and args.worm.suffix == ".json":
            raise ValueError(f"there is no {args.worm}")
        server = CrawlServer(source or WormTraining(args.worm), args.port)
    except (ValueError, OSError, OverflowError) as error:
        sys.exit(str(error))
    if source is not None:
        print(f"See it crawl: {server.url} (Ctrl+C stops it)", flush=True)
        if not args.no_open:
            threading.Timer(0.5, webbrowser.open, (server.url,)).start()
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
