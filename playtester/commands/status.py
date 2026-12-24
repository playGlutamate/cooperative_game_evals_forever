"""`playtester status plan.toml`: a page with all playtests of a plan, their history and their findings."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.commands import Commands
    from playtester.status import Standing

ORDER = 47


def _as_json(one: Standing) -> dict[str, object]:
    return {
        "name": one.name,
        "state": one.state,
        "missing": one.readiness.missing,
        "history": [dataclasses.asdict(kept) for kept in one.history],
        "findings": [dataclasses.asdict(found) for found in one.findings],
    }


def _run(args: argparse.Namespace) -> int:
    from playtester.agents.record import now
    from playtester.scheduler import read_plan
    from playtester.status import page, status

    file = Path(args.plan)
    playtests, words = read_plan(file)
    if "history" not in words:
        raise PlaytesterError(f"{file.name} keeps no results.", 'Add history = "history" at its top.')
    found = status(playtests, words["history"], folder=file.parent)
    if args.json:
        print(json.dumps([_as_json(one) for one in found], ensure_ascii=False, indent=2))
        return 0
    out = Path(args.out) if args.out else file.parent / words["history"] / "status.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(found, now()), encoding="utf-8", newline="\n")
    print(f"{sum(one.readiness.ready for one in found)} of {len(found)} ready\n\n{out.resolve()}")
    if sys.stdout.isatty() and not args.no_open:
        webbrowser.open(out.resolve().as_uri())
    return 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "status", help="one page with all playtests of a plan, their history and findings",
        description="Makes one HTML page from the results that `playtester schedule` kept: which playtests "
        "are ready, every run with its numbers, container and commit, and each finding with the first and "
        "the last time that it was seen. Plays nothing and costs nothing.",
    )  # fmt: skip
    parser.add_argument("plan", help="the file, such as plan.toml")
    parser.add_argument("--out", metavar="FILE", help="the page (status.html in the plan's `history`)")
    parser.add_argument("--json", action="store_true", help="print the same for a program, and make no page")
    parser.add_argument("--no-open", action="store_true", help="only say where it is")
    parser.set_defaults(run=_run)
