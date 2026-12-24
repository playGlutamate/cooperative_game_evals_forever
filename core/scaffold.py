"""Creates a small working game and a task on it, which pass every check before you change anything."""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from importlib.util import find_spec
from pathlib import Path

from core import tasks
from core.errors import UsageError
from core.probes import load_environment
from core.tasks import shard

TEMPLATES = Path(__file__).resolve().parent / "templates"
OWNER = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
NAME = re.compile(r"[a-z][a-z0-9_]{1,39}")
SOLUTION = Path("task/solution/actions.json")


def _title(name: str) -> str:
    return name.replace("_", " ").capitalize()


def _parse(name: str) -> tuple[str, str, str]:
    owner, _, rest = name.lower().partition("/")
    game, _, task = rest.partition("/")
    task = task or f"win_{game}"[:40]
    if not OWNER.fullmatch(owner) or not NAME.fullmatch(game) or not NAME.fullmatch(task):
        raise UsageError(
            f"{name!r} should look like you/your_game or you/your_game/your_task: your GitHub name, "
            "then names of 2 to 40 lowercase letters, digits and underscores that start with a letter"
        )
    return owner, game, task


def _fill(template: Path, target: Path, words: dict[str, str]) -> dict[Path, str]:
    """Every file of a template with its words replaced, in names as well as in text."""

    def replaced(text: str) -> str:
        for old, new in words.items():
            text = text.replace(old, new)
        return text

    return {
        target / replaced(file.relative_to(template).as_posix()): replaced(file.read_text(encoding="utf-8"))
        for file in sorted(template.rglob("*"))
        if file.is_file() and "__pycache__" not in file.parts
    }


def create(name: str) -> tuple[Path, bool]:
    """Write the task, and the game too if there is none yet. Returns the task's folder and whether it did."""
    owner, game, task = _parse(name)
    home = tasks.ENVIRONMENTS / shard(owner) / owner / game
    environment, folder = home / "environment", home / "derived_tasks" / task
    if folder.exists():
        raise UsageError(f"{owner}/{game}/{task} already exists")
    if any(t.path.name == task for t in tasks.all_tasks()):
        raise UsageError(f"there is already a task called {task}. Choose another name: {owner}/{game}/<task>")
    words = {
        "xxownerxx": owner, "xxshardxx": shard(owner), "xxgamexx": game, "xxtaskxx": task,
        "xxtitlexx": _title(game), "xxtasktitlexx": _title(task),
    }  # fmt: skip
    new_game = not environment.exists()
    files: dict[Path, str] = {}
    if new_game:
        # The game becomes a Python module of this name, so it must not hide another one.
        if game in sys.stdlib_module_names or find_spec(game) is not None:
            raise UsageError(f"{game!r} is already the name of a Python module. Choose another name")
        words |= {
            "XxClassxX": "".join(part.capitalize() for part in game.split("_")),
            "xxmodulexx": f"{game}.env", "xxversionxx": "0.1.0", "xxprogressxx": 'float(state["found"]) / 3',
        }  # fmt: skip
        files |= _fill(TEMPLATES / "environment", environment, words)
    else:
        settings = tomllib.loads((environment / "environment.toml").read_text(encoding="utf-8"))
        module, _, class_name = str(settings["entrypoint"]).partition(":")
        load_environment(environment)
        words |= {
            "XxClassxX": class_name, "xxmodulexx": module, "xxversionxx": str(settings["version"]),
            "xxprogressxx": "0.0",
        }  # fmt: skip
    files |= _fill(TEMPLATES / "task", folder, words)
    if not new_game:
        files[folder / SOLUTION] = "[]\n"
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        # Not the line ends of Windows: they would change the hash of a task, and stop its shell scripts.
        path.write_text(text, encoding="utf-8", newline="\n")
    return folder, new_game


def cmd_new(args: argparse.Namespace) -> bool:
    from core.doctor import CLI

    folder, new_game = create(args.name)
    task, home = folder.name, folder.parent.parent
    root = tasks.ENVIRONMENTS.parent
    print(f"Created {folder.relative_to(root).as_posix()}")
    if new_game:
        print(f"Created {(home / 'environment').relative_to(root).as_posix()}\n\nIt all works already. Try:")
        print(f"  {CLI} play {home.name}")
        print(f"  {CLI} gallery    (your game stands beside the others)")
        print(f"  uv run pytest {home.relative_to(root).as_posix()}")
        print(f"  {CLI} check {task}    (needs Docker)")
        print(f"\nThen make the game yours, starting in environment/{home.name}/env.py.")
        print("docs/first-task.md leads you through it in small steps.")
    else:
        rules = f"task/shared/{task}_rules.py"
        print(f"\nThree things are yours to write before `{CLI} check {task}` passes:")
        print(f"  {SOLUTION.as_posix()}    actions that win, as in the other tasks")
        print("  task/instruction.md    what the agent is told")
        print(f"  {rules}    `progress`, for partial credit")
        print("docs/authoring-tasks.md explains the rest.")
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    new = commands.add_parser("new", help="create a small working game and a task, ready to change")
    new.add_argument("name", help="you/your_game, or you/your_game/your_task to add a task to a game")
    new.set_defaults(run=cmd_new)
