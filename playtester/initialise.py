"""`playtester init`: sets up a game's own repository.

It finds the engine, shows everything that it would write, and writes only after a yes. A second time it
does only what is still missing. A file that you have changed is never replaced without --replace.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shlex
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from playtester.engines import Change, Engine, Found, choose, engines, find_games
from playtester.errors import PlaytesterError
from playtester.taste.lengths import GOALS

if TYPE_CHECKING:
    from playtester.commands import Commands

SETTINGS = "playtester.toml"
TEMPLATES = Path(__file__).parent / "templates"
WORKFLOW = Path(".github/workflows/playtest.yml")
RESULTS = ".playtester/"
# Codex reads the first folder, Claude Code the second.
SKILLS = tuple(Path(folder) / "skills/is-it-fun/SKILL.md" for folder in (".agents", ".claude"))
MARKED = re.compile(r"<!-- playtester: start.*?<!-- playtester: end -->\n?", re.DOTALL)
MOST_LINES = 40  # of one difference on the screen


@dataclass(frozen=True, slots=True)
class Step:
    """One file to write. `old` is None for a new one."""

    path: Path
    new: bytes
    old: bytes | None
    why: str


@dataclass(frozen=True, slots=True)
class Plan:
    root: Path
    steps: list[Step]
    # Copies in the game that differ from ours, and stay as they are.
    kept: list[Path]
    next: tuple[str, ...]


def _same(one: bytes, other: bytes) -> bool:
    """Git on Windows changes line ends, which is not a change that the person made."""
    return one.replace(b"\r\n", b"\n") == other.replace(b"\r\n", b"\n")


def _above_goals(settings: bytes) -> bytes:
    """The person is meant to fill in what stands under [goals], so that part may differ."""
    return settings.partition(b"[goals]")[0].rstrip()


def _text_step(path: Path, text: str, why: str) -> Step | None:
    """Keeps the line ends and the byte order mark that the file has."""
    old = path.read_bytes() if path.exists() else None
    new = text.replace("\r\n", "\n").encode()
    if old is not None:
        if b"\r\n" in old:
            new = new.replace(b"\n", b"\r\n")
        if old.startswith(b"\xef\xbb\xbf") and not new.startswith(b"\xef\xbb\xbf"):
            new = b"\xef\xbb\xbf" + new
        if _same(old, new):
            return None
    return Step(path, new, old, why)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig") if path.exists() else ""


def _join(before: str, after: str, gap: str) -> str:
    return after if not before.strip() else before.rstrip("\n") + gap + after


def _agents_text(root: Path) -> Step | None:
    """Agents read AGENTS.md. A repository that has only a CLAUDE.md keeps that as its one file."""
    path = root / "AGENTS.md"
    if not path.exists() and (root / "CLAUDE.md").exists():
        path = root / "CLAUDE.md"
    part = (TEMPLATES / "agents.md").read_text(encoding="utf-8").strip("\n") + "\n"
    text = _read(path)
    new = MARKED.sub(lambda _: part, text, count=1) if MARKED.search(text) else _join(text, part, "\n\n")
    return _text_step(path, new, "tells coding agents how to playtest this game")


def _skills(root: Path) -> list[Step]:
    """Beside playtester.toml. One that is there already may have been changed by the person, and stays."""
    text = (TEMPLATES / "skill.md").read_text(encoding="utf-8")
    why = "how to find out whether the game is fun"
    return [Step(root / one, text.encode(), None, why) for one in SKILLS if not (root / one).exists()]


def _ignore(root: Path) -> Step | None:
    path = root / ".gitignore"
    text = _read(path)
    if any(line.strip().strip("/") == RESULTS.strip("/") for line in text.splitlines()):
        return None
    return _text_step(path, _join(text, RESULTS + "\n", "\n"), "keeps reports out of Git")


def _repository(root: Path) -> Path:
    return next((folder for folder in (root, *root.parents) if (folder / ".git").exists()), root)


def _workflow(root: Path) -> Step | None:
    text = (TEMPLATES / "github-workflow.yml").read_text(encoding="utf-8")
    path = _repository(root) / WORKFLOW
    if path.exists():
        return None  # The person may have changed it, as its first line invites them to.
    return _text_step(path, text, "playtests on GitHub, when asked")


def _inside(root: Path, change: Change) -> Path:
    path = Path(os.path.abspath(root / change.path))
    if not path.is_relative_to(root):
        raise PlaytesterError(f"The adapter wants to change {path}, which is outside the game's folder.")
    return path


def adapter(engine: Engine, root: Path, *, replace: bool) -> tuple[list[Step], list[Path]]:
    steps: list[Step] = []
    kept: list[Path] = []
    for source, target in engine.copies(root):
        new = source.read_bytes()
        old = target.read_bytes() if target.exists() else None
        if old is not None and _same(old, new):
            continue
        if old is not None and not replace:
            kept.append(target)
        else:
            steps.append(Step(target, new, old, "the adapter"))
    changed = [_text_step(_inside(root, one), one.text, one.why) for one in engine.changes(root)]
    return [*steps, *(step for step in changed if step is not None)], kept


def _is_address(target: str) -> bool:
    return bool(re.match(r"https?://", target)) or target.lower().endswith((".html", ".htm"))


def _command(target: str, root: Path) -> list[str]:
    """`target` is one file, or a whole command."""
    file = Path(target).expanduser()
    if file.is_file():
        words = [target]
    else:
        try:
            words = shlex.split(target, posix=os.name != "nt")
        except ValueError as error:
            raise PlaytesterError(f"`{target}` is not a command: {error}.") from error
    if not words:
        raise PlaytesterError("--screen needs a program or an address.")
    program = Path(words[0]).expanduser()
    if program.is_file():
        full = Path(os.path.abspath(program))
        inside = full.is_relative_to(root)
        words[0] = f"./{full.relative_to(root).as_posix()}" if inside else str(full)
    elif shutil.which(words[0]) is None:
        raise PlaytesterError(f"There is no program `{words[0]}`.", "Give its path from where you are.")
    return words


def _toml(value: str | list[str]) -> str:
    """JSON's way of writing a text or a list of texts is also TOML's."""
    return json.dumps(value, ensure_ascii=False)


BY_ITS_PICTURE = """\
# The agent sees pictures of the game's window, and has keys and a mouse.
way = "screen\""""


def screen_settings(target: str, root: Path) -> str:
    if _is_address(target):
        if not target.startswith("http"):
            file = Path(os.path.abspath(Path(target).expanduser()))
            if not file.is_file():
                raise PlaytesterError(f"There is no file {target}.")
            target = file.relative_to(root).as_posix() if file.is_relative_to(root) else str(file)
        how = f"url = {_toml(target)}"
    else:
        how = f"command = {_toml(_command(target, root))}\n{BY_ITS_PICTURE}"
    return f"""\
[game]
name = {_toml(root.name)}
{how}
"""


def make_plan(folder: Path, args: argparse.Namespace) -> Plan:
    """Reads the repository and changes nothing."""
    engine: Engine | None = None
    if args.screen:
        root = folder
        settings = screen_settings(args.screen, root)
        steps: list[Step] = []
        kept: list[Path] = []
        following: tuple[str, ...] = ()
    else:
        found = _one_game(folder, args.engine)
        engine, root = found.engine, found.root
        print(f"Found {engine.title}: {root}")
        steps, kept = adapter(engine, root, replace=args.replace)
        settings = engine.settings(root)
        following = engine.steps(root)
    file = root / SETTINGS
    if not file.exists():
        steps.insert(0, Step(file, (settings.rstrip("\n") + "\n" + GOALS).encode(), None, "the settings"))
    elif args.screen and not _same(_above_goals(file.read_bytes()), settings.encode().rstrip()):
        raise PlaytesterError(
            f"{file} is there already, and stays as it is.",
            f"Write this in it, or move it away and run this again:\n{settings}",
        )
    extra = [_agents_text(root), *_skills(root), _ignore(root), _workflow(root) if args.github else None]
    return Plan(root, [*steps, *(step for step in extra if step is not None)], kept, following)


def _one_game(folder: Path, name: str | None) -> Found:
    known = engines()
    chosen = choose(name, known)
    games = find_games(folder, chosen)
    if len(games) == 1:
        return games[0]
    if games:
        listed = "\n".join(f"  {game.root}  ({game.engine.title})" for game in games)
        raise PlaytesterError(f"There is more than one game here:\n{listed}", "playtester init <folder>")
    if name is not None:
        return Found(chosen[0], folder)
    titles = ", ".join(engine.title for engine in known)
    raise PlaytesterError(
        f"No game found in {folder}. Looked for: {titles}.",
        "Go to the folder of your game, or name its engine with --engine. An agent can also play any program "
        "or web page as it is: playtester init --screen <program or address>",
    )


def _difference(step: Step, name: str) -> list[str]:
    old = (step.old or b"").decode(errors="replace").splitlines()
    new = step.new.decode(errors="replace").splitlines()
    lines = list(difflib.unified_diff(old, new, name, name, lineterm="", n=1))[2:]
    more = len(lines) - MOST_LINES
    return lines[:MOST_LINES] + ([f"... and {more} more lines"] if more > 0 else [])


def _name(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


def show(plan: Plan) -> None:
    """New files in a line each, and every changed line of a file that is there already."""
    for step in plan.steps:
        name = _name(step.path, plan.root)
        print(f"  {'new   ' if step.old is None else 'change'} {name}  ({step.why})")
        if step.old is not None:
            print("\n".join(f"           {line}" for line in _difference(step, name)))
    for path in plan.kept:
        print(f"  keep   {_name(path, plan.root)}  (differs from ours: --replace takes ours)")


def _agreed(args: argparse.Namespace) -> bool:
    if args.yes:
        return True
    if not sys.stdin.isatty():
        return False
    try:
        answer = input("\nWrite this? [Y/n] ")
    except EOFError:
        return False
    return answer.strip().lower() in ("", "y", "yes")


def write(plan: Plan) -> None:
    for step in plan.steps:
        try:
            step.path.parent.mkdir(parents=True, exist_ok=True)
            step.path.write_bytes(step.new)
        except OSError as error:
            raise PlaytesterError(
                f"Cannot write {step.path}: {error.strerror}.", "Mend that, then run this again."
            ) from error


def _say_next(plan: Plan) -> None:
    steps = [*plan.next]
    if plan.root != Path.cwd():
        steps.insert(0, f"cd {shlex.quote(str(plan.root))}")
    steps.append("Write a goal for `short` and for `long` under [goals] in playtester.toml")
    steps.append("playtester doctor")
    print("\nNext:")
    for number, step in enumerate(steps, 1):
        print(f"  {number}. {step}")


def init(args: argparse.Namespace) -> int:
    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir():
        raise PlaytesterError(f"There is no folder {folder}.")
    plan = make_plan(folder, args)
    if plan.steps or plan.kept:
        print("\nTo write:" if plan.steps else "")
        show(plan)
    if not plan.steps:
        print("Everything is set up already. Nothing was changed.")
    elif args.dry_run:
        print("\nNothing was changed.")
        return 0
    elif not _agreed(args):
        print("\nNothing was changed. To write this: add --yes to the same command")
        return 1
    else:
        write(plan)
        print(f"\nDone: {len(plan.steps)} file{'s' * (len(plan.steps) != 1)} written.")
    _say_next(plan)
    return 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "init",
        help="set up this game's repository",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("folder", nargs="?", default=".", help="where the game is (default: here)")
    way = parser.add_mutually_exclusive_group()
    way.add_argument("--engine", help="if it is not found by itself: godot, unity, monogame, unreal ...")
    way.add_argument(
        "--screen", metavar="PROGRAM_OR_ADDRESS", help="play a program or web page as it is, without adapter"
    )
    parser.add_argument("--github", action="store_true", help="also write a workflow for GitHub Actions")
    parser.add_argument("--replace", action="store_true", help="replace adapter files that differ from ours")
    parser.add_argument("--yes", "-y", action="store_true", help="write without asking")
    parser.add_argument("--dry-run", action="store_true", help="only show what would be written")
    parser.set_defaults(run=init)
