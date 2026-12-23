"""`core.cli results`: fills the tables in docs/results.md from the tasks and the posted attempts.

Each table sits between two comments, `<!-- tasks: user/game -->` and `<!-- end of tasks -->`. Everything else
on the page is written by hand and never touched. A game without these comments is not on the page.
"""

from __future__ import annotations

import argparse
import os
import re
from collections.abc import Sequence
from html import escape
from pathlib import Path

from core.errors import UsageError, suggest
from core.listing import starters
from core.models import is_isolated
from core.rollouts import Catalog, load_catalog
from core.tasks import REPO, Task
from interfaces import CLAUDE_HARNESS, PlayerModel, RolloutRecord

PAGE = REPO / "docs" / "results.md"
COMMAND = "uv run python -m core.cli results"
START, END = "<!-- tasks: {} -->", "<!-- end of tasks -->"
BLOCK = re.compile(r"<!-- tasks: (\S+) -->\n(.*?)<!-- end of tasks -->", re.DOTALL)
MARKDOWN = re.compile(r"[\\`*_\[\]!~]")
CLAUDE = re.compile(r"claude-([a-z]+)-(\d+)-(\d+)")


def _model(player: PlayerModel) -> str:
    """`claude-opus-5-6` as people say it. Other names stay as they were typed."""
    found = CLAUDE.fullmatch(player.model)
    name = f"Claude {found[1].capitalize()} {found[2]}.{found[3]}" if found else _plain(player.model)
    return name if player.harness == CLAUDE_HARNESS else f"{name} ({_plain(player.harness)})"


def _plain(text: str) -> str:
    """Words from a record, shown as they are: no tag, link, picture or bold type, and no new cell."""
    text = MARKDOWN.sub(r"\\\g<0>", escape(" ".join(text.split()), quote=False))
    # GitHub also makes links out of bare addresses.
    return text.replace("|", "&#124;").replace("://", "&#58;//").replace("www.", "www&#46;")


def _players(record: RolloutRecord) -> tuple[PlayerModel, ...]:
    # Records from before seats were written down have one model for everyone.
    return record.players or (PlayerModel(record.model, record.effort),)


def _outcome(record: RolloutRecord) -> str:
    minutes = round(record.duration_sec / 60)
    took = f"{minutes} min" if minutes else "under a minute"
    if record.status == "timeout":
        took += ", stopped by the time limit"
    return f"{_plain(record.verdict.summary).rstrip('.')} ({took})"


def _match(record: RolloutRecord) -> str:
    names = [_model(p) for p in _players(record)]
    winner = record.verdict.winner
    if not record.verdict.passed:
        return f"{' against '.join(names)}, not finished: {_outcome(record)}"
    if winner is None:
        return f"{' against '.join(names)}, a draw: {_outcome(record)}"
    losers = " and ".join(name for seat, name in enumerate(names) if seat != winner)
    return f"**{names[winner]}** beat {losers}: {_outcome(record)}"


def _attempts(task: Task, records: Sequence[RolloutRecord]) -> list[str]:
    """One line per model, or per match if the players are opponents."""
    if task.competitive:
        return [_match(r) for r in records]
    groups: dict[str, list[RolloutRecord]] = {}
    for record in records:
        names = " and ".join(dict.fromkeys(_model(p) for p in _players(record)))
        groups.setdefault(names, []).append(record)
    lines = []
    for names, mine in sorted(groups.items()):
        passed = sum(r.verdict.passed for r in mine)
        if len(mine) > 1:
            lines.append(f"{names}: passed {passed} of {len(mine)}")
        else:
            lines.append(f"{names}: {'**passed**' if passed else 'failed'}, {_outcome(mine[0])}")
        if not all(is_isolated(r.harness) for r in mine):
            lines[-1] += ", with tools of its own"
    return lines


def table(catalog: Catalog, game: str, page: Path = PAGE) -> str:
    """The Markdown table of one game, with links that work from `page`."""
    homes = {e.id: e.path for e in catalog.environments}
    if game not in homes:
        raise UsageError(
            f"{page.name} has a table for {game!r}, which is no game. {suggest(game, list(homes))}"
        )
    first = starters()
    tasks = [t for t in catalog.tasks if t.environment_dir == homes[game]]
    pictures = any((t.path / "picture.jpg").is_file() for t in tasks)
    rows = ["| Task | Posted attempts |", "|---|---|"]
    if pictures:
        rows = ["| | Task | Posted attempts |", "|---|---|---|"]
    for task in tasks:
        link = Path(os.path.relpath(task.path, page.parent)).as_posix()
        posted = [r for r in catalog.rollouts if r.record.task == task.id]
        lines = _attempts(task, sorted((r.record for r in posted if r.current), key=lambda r: r.run_id))
        nothing = "Only at an older version" if posted else "None yet"
        mark = " **A good first task.**" if task.id in first else ""
        cells = [
            f"[`{task.path.name}`]({link})<br>{_plain(task.title)}.{mark}",
            "<br>".join(lines) or nothing,
        ]
        if pictures:
            # The title beside it says what it shows, so a screen reader can skip it.
            has_one = (task.path / "picture.jpg").is_file()
            cells.insert(0, f'<img src="{link}/picture.jpg" width="200" alt="">' if has_one else " ")
        rows.append(f"| {' | '.join(cells)} |")
    return "\n".join(rows) + "\n"


def fill(text: str, catalog: Catalog) -> str:
    """The page with every table made anew."""
    if text.count("<!-- tasks:") != len(BLOCK.findall(text)):
        raise UsageError(f"a table in {PAGE.name} does not end with {END}")
    return BLOCK.sub(lambda m: f"{START.format(m[1])}\n\n{table(catalog, m[1])}\n{END}", text)


def cmd_results(args: argparse.Namespace) -> bool:
    catalog = load_catalog()
    old = PAGE.read_text(encoding="utf-8")
    new = fill(old, catalog)
    shown = PAGE.relative_to(REPO).as_posix()
    if new == old:
        print(f"{shown} is up to date")
    elif args.check:
        print(f"{shown} is out of date. To fix it: {COMMAND}")
        return False
    else:
        PAGE.write_text(new, encoding="utf-8", newline="\n")
        print(f"wrote {shown}")
    listed = set(BLOCK.findall(new))
    for entry in catalog.environments:
        if entry.id not in {game for game, _ in listed}:
            print(f"{entry.id} is not on the page. To add it: a heading, {START.format(entry.id)} and {END}")
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    results = commands.add_parser(
        "results", help="fill the tables in docs/results.md from the posted attempts"
    )
    results.add_argument(
        "--check", action="store_true", help="change nothing, and fail if they are out of date"
    )
    results.set_defaults(run=cmd_results)
