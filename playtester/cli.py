"""The command `playtester`. Each command is one file in `commands/`, found by itself: see there."""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import sys
from collections.abc import Sequence

from playtester import __version__, plugins
from playtester.errors import PlaytesterError

COMMANDS = "playtester.commands"
EPILOG = "Start with `playtester init` in the folder of your game."


def build_parser(only: str | None = None) -> argparse.ArgumentParser:
    """With `only`, loads no other command, which keeps each one quick to start."""
    parser = argparse.ArgumentParser(
        prog="playtester", description="Let any agent playtest your game.", epilog=EPILOG
    )
    parser.add_argument("--version", action="version", version=f"playtester {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="<command>")
    modules = [plugins.load(COMMANDS, only)] if only else plugins.load_all(COMMANDS)
    for module in modules:
        command = commands.add_parser(
            module.__name__.rsplit(".", 1)[-1],
            help=module.SUMMARY,
            description=module.__doc__,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        module.add_arguments(command)
        command.set_defaults(run=module.run)
    return parser


def _plain_streams() -> None:
    """A Windows console with an old code page must not turn a letter into a crash."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")


def run(arguments: Sequence[str]) -> int:
    """0 is success, 1 a result that is not good, and 2 a problem that the person must fix first."""
    known = arguments[0] if arguments and arguments[0] in plugins.names(COMMANDS) else None
    parser = build_parser(known)
    args = parser.parse_args(arguments)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        return int(args.run(args) or 0)
    except PlaytesterError as error:
        if os.environ.get("PLAYTESTER_DEBUG"):
            raise
        sys.stdout.flush()
        print(f"playtester: {error.message}", file=sys.stderr)
        if error.fix:
            print(f"  fix: {error.fix}", file=sys.stderr)
        return 2


def main() -> None:
    _plain_streams()
    try:
        code = run(sys.argv[1:])
        sys.stdout.flush()
    except KeyboardInterrupt:
        code = 130
    except BrokenPipeError:
        # Whoever read our output has closed it, as `| head` does.
        with contextlib.suppress(OSError):
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        code = 0
    raise SystemExit(code)
