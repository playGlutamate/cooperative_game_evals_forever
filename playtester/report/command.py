"""`playtester report`: opens the last report, makes one again from its record, or compares two runs."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from playtester.agents.scripted import find_run
from playtester.report.write import write_report


def command(args: argparse.Namespace) -> int:
    from playtester.report import compare

    root = Path()
    after = write_report(find_run(args.after or args.first, root))
    if args.after:
        before = write_report(find_run(args.first, root))
        data = compare.compare(before.data, after.data)
        text = compare.markdown(data)
        stem = after.path / f"compared-with-{before.path.name}"
        stem.with_name(stem.name + ".md").write_text(text, encoding="utf-8", newline="\n")
        whole = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        stem.with_name(stem.name + ".json").write_text(whole, encoding="utf-8", newline="\n")
        print(whole if args.json else text, end="")
        return 0
    if args.json:
        print((after.path / "report.json").read_text(encoding="utf-8"), end="")
    elif args.markdown:
        print((after.path / "report.md").read_text(encoding="utf-8"), end="")
    else:
        page = (after.path / "report.html").resolve()
        print(f"{after.headline}\n\n{page}")
        if sys.stdout.isatty() and not args.no_open:
            webbrowser.open(page.as_uri())
    return 0


def add_command(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = commands.add_parser(
        "report", help="open the last report, or compare two runs",
        description="Opens the report of a run. With two runs, compares them, before and after a change.",
    )  # fmt: skip
    parser.add_argument(
        "first", metavar="run", nargs="?", default="last", help="its name or folder (the last one)"
    )
    parser.add_argument("after", nargs="?", help="a second run, to compare the first one with")
    parser.add_argument("--markdown", action="store_true", help="print it, for a pull request")
    parser.add_argument("--json", action="store_true", help="print it, for a program")
    parser.add_argument("--no-open", action="store_true", help="only say where it is")
    parser.set_defaults(run=command)
