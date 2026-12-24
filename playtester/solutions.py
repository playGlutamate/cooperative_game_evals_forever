"""Whether each goal of a game can be reached, and not by doing nothing. No model is asked.

A goal that nobody can reach, or that everybody reaches, says nothing about whoever plays it.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from playtester.agents.interface import UsageError
from playtester.agents.scripted import script
from playtester.errors import PlaytesterError
from playtester.scheduler import Playtest, Result, schedule
from playtester.settings import CheckSettings, Settings

SOLUTION_MINUTES = 60.0  # The limits are for players who think. A solution only has to come to its end.
Kind = Literal["solution", "idle"]


@dataclass(frozen=True)
class Checked:
    """One play. `status` is empty if there was none, and then `why` says what was missing."""

    goal: str
    """Empty: the whole game."""
    kind: Kind
    ok: bool
    status: str = ""
    actions: int = 0
    why: str = ""
    path: Path | None = None
    """The folder with its report."""

    def to_json(self) -> dict[str, Any]:
        return {**dataclasses.asdict(self), "path": str(self.path) if self.path else None}

    def __str__(self) -> str:
        what = "the solution wins" if self.kind == "solution" else "waiting does not win"
        said = f"{what}, {self.status} after {self.actions} actions" if self.ok else f"{self.why}"
        where = f"  {self.path}" if self.path and not self.ok else ""
        return f"{'ok  ' if self.ok else 'FAIL'}  {self.goal or 'the whole game'}: {said}{where}"


def check(
    settings: Settings,
    goals: Sequence[str] | None = None,
    *,
    parallel: int = 4,
    say: Callable[[object], None] = lambda line: None,
) -> list[Checked]:
    """Plays the solution of each goal, and then idly. `say` hears of each play as soon as it is done."""
    parts = _parts(settings, goals)
    lacking = [name for name, part in parts.items() if not part.check.solution]
    if len(lacking) == len(parts):
        raise PlaytesterError(
            "There is no solution to check.",
            'Name a file of actions that wins: solution = "solution.txt" under [check] or [goals.<name>].',
        )
    for name in lacking:
        say(f"--    {name or 'the whole game'}: has no `solution`, so only waiting is tried")
    found: dict[tuple[str, Kind], Checked] = {}
    plays: dict[str, tuple[str, Kind]] = {}
    playtests = []
    for name, part in parts.items():
        kinds: tuple[Kind, ...] = ("idle",) if name in lacking else ("solution", "idle")
        for kind in kinds:
            found[name, kind] = Checked(name, kind, ok=False)  # keeps the order
            try:
                one = _playtest(settings, part.check, name, kind)
            except UsageError as error:
                found[name, kind] = Checked(name, kind, ok=False, why=_missing(kind, error))
                say(found[name, kind])
            else:
                plays[one.name] = name, kind
                playtests.append(one)

    def done(result: Result) -> None:
        name, kind = plays[result.playtest.name]
        found[name, kind] = _judge(name, kind, result)
        say(found[name, kind])

    schedule(playtests, parallel=parallel, on_done=done, folder=settings.root)
    return list(found.values())


def _parts(settings: Settings, goals: Sequence[str] | None) -> dict[str, Settings]:
    """The settings of each goal, by its name. The whole game is one too, if it has a solution."""
    names = list(goals or settings.named_goals)
    parts = {}
    for name in names:
        part, _, known = settings.for_goal(name)
        if not known:
            raise PlaytesterError(f"There is no goal `{name}` in playtester.toml.")
        parts[name] = part
    if not names or (settings.check.solution and not goals):
        parts[""] = settings
    return parts


def _playtest(settings: Settings, files: CheckSettings, name: str, kind: Kind) -> Playtest:
    file = files.solution if kind == "solution" else files.idle
    limits: dict[str, Any] = {}
    if file:
        limits = {"max_actions": len(script(settings.root / file).moves) + 1, "max_minutes": SOLUTION_MINUTES}
    if kind == "solution":
        settings = _with_env(settings, name)
    agent = dataclasses.replace(settings.agent, pictures=False, players=("first-timer",))
    return Playtest(
        dataclasses.replace(settings, agent=agent),
        agents=(f"script:{file}" if file else "idle",),
        goal=name or None,
        name=f"{name}/{kind}",
        **limits,
    )


def _with_env(settings: Settings, name: str) -> Settings:
    """With the `env` of [check], which comes after that of the game and of the goal."""
    more = settings.check.env
    if not name:
        game = dataclasses.replace(settings.game, env={**settings.game.env, **more})
        return dataclasses.replace(settings, game=game)
    goal = settings.named_goals[name]
    goal = dataclasses.replace(goal, env={**goal.env, **more})
    return dataclasses.replace(settings, named_goals={**settings.named_goals, name: goal})


def _missing(kind: Kind, error: PlaytesterError) -> str:
    return f"the file for `{kind}` is no use: {error.message}. If a program writes it, run that first"


def _judge(name: str, kind: Kind, result: Result) -> Checked:
    report = result.report
    if report is None:
        return Checked(name, kind, ok=False, status="failed", why=result.error)
    actions, status = report.actions, result.status
    refused = sum(one["refused"] for one in report.data["players"])
    if not result.ok:
        trouble = "the game crashed or hung" if result.crashed else "; ".join(result.problems)
        why = trouble or f"played again, it came out differently: {result.replay}"
    elif kind == "solution" and status != "won":
        why = f"the solution does not win: {status} after {actions} actions, {refused} of them refused"
    elif kind == "idle" and status == "won":
        why = f"waiting wins, after {actions} actions"
    else:
        why = ""
    return Checked(name, kind, not why, status, actions, why, result.path)
