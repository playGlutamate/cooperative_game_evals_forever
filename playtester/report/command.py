"""`playtester report`: opens the last report, makes one again from its record, or compares two runs."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from playtester.agents.scripted import find_run
from playtester.report.write import write_report


def _root() -> Path:
    """The folder of the nearest playtester.toml, as `run` uses it, or this one."""
    from playtester.settings import find_settings

    found = find_settings()
    return found.parent if found else Path()


def command(args: argparse.Namespace) -> int:
    from playtester.report import compare

    if args.schema:
        from playtester.report.schema import REPORT

        print(json.dumps(REPORT, indent=2))
        return 0
    root = _root()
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
