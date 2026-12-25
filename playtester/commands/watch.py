"""`playtester watch`: what code can measure about a film, without a model."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands
    from playtester.films.picture import Box

ORDER = 60


def _box(text: str) -> Box:
    from playtester.errors import PlaytesterError
    from playtester.films.picture import Box

    name, equals, numbers = text.rpartition("=")
    try:
        x, y, width, height = (float(number) for number in numbers.split(","))
    except ValueError:
        equals = ""
    if not equals or not name:
        fix = "write it like this: --covered buttons=0.85,0.4,0.15,0.5"
        raise PlaytesterError(f"--covered {text} is not a name with four numbers", fix)
    return Box(name, x, y, width, height)


def _run(args: argparse.Namespace) -> int:
    import json

    from playtester.films.measure import measure
    from playtester.films.words import overview

    covered = [_box(text) for text in args.covered]
    sheets = Path(args.sheets) if args.sheets else None
    facts = measure(Path(args.film), covered=covered, sheets=sheets)
    text = json.dumps(facts.to_json(), indent=1, ensure_ascii=False)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(f"{text}\n", encoding="utf-8")
    print(text if args.json else overview(facts))
    if not args.json and sheets:
        print("\n".join(str(sheets / sheet.file) for sheet in facts.sheets))
    return 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "watch", help="measure a film: movement, cuts, loop, sound",
        description="Measures a trailer, a short or a recording with ffmpeg: when something first moves, "
        "where it stands still, light, cuts, how the end meets the start, and the sound. "
        "No model, no cost, and no "
        "opinion: nothing here says whether the film is good.",
    )  # fmt: skip
    add = parser.add_argument
    add("film", help="any video file that ffmpeg can read")
    add("--covered", action="append", default=[], metavar="NAME=X,Y,W,H",
        help="a part of the picture that something will cover, in shares from 0 to 1")  # fmt: skip
    add("--sheets", metavar="FOLDER", help="write contact sheets there: numbered pictures with their times")
    add("--json", action="store_true", help="print it for a program")
    add("--out", metavar="FILE", help="write the JSON there too")
    parser.set_defaults(run=_run)
