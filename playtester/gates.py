"""Is the game ready? A plan says what must be true of its playtests, and the results that were kept answer.

    history = "history"            # in plan.toml: where `schedule` keeps results. Commit this folder

    [gates]                        # for every playtest of the plan
    plays = 2                      # look at the newest 2 plays
    wins = 1                       # at least one of them was won
    current = true                 # they were played after the last change of the game
    without = ["crash", "stuck"]   # findings that none of them may have
    at_least = { enjoyment = 0.5, clarity = 0.6 }
    at_most = { confusion = 0.4 }

What is not known never passes: a criterion needs the judge to have scored it in each of these plays.
Models played and judged, so a gate finds games that are not ready. It does not prove that one is good.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from statistics import fmean
from typing import TYPE_CHECKING, Any

from playtester.errors import PlaytesterError
from playtester.history import Kept, read

if TYPE_CHECKING:
    from playtester.scheduler import Playtest


class GatesError(PlaytesterError):
    """The gates themselves are wrong, so nothing was decided."""


@dataclass(frozen=True, slots=True)
class Gates:
    plays: int = 1
    """How many plays are looked at, always the newest. With fewer, the game is not ready."""
    wins: int = 0
    current: bool = False
    """Only plays of the game as it is now count: see playtester/changes.py."""
    without: tuple[str, ...] = ("crash", "hang", "no_start")
    """Kinds of finding, as in report.json."""
    at_least: Mapping[str, float] = field(default_factory=dict)
    """For the mean of these plays: a criterion of the judge, a scale of the players, or a number of
    `playtester report OLD NEW`."""
    at_most: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Readiness:
    """Whether one playtest passes its gates."""

    name: str
    missing: tuple[str, ...]
    """Why it is not ready, one sentence each."""
    plays: tuple[Kept, ...]
    """The ones that were looked at, the oldest first."""

    @property
    def ready(self) -> bool:
        return not self.missing

    def __str__(self) -> str:
        if self.ready:
            return f"ready      {self.name}"
        return "\n".join([f"NOT READY  {self.name}", *(f"           - {why}" for why in self.missing)])


def _number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def read_gates(*tables: Mapping[str, Any]) -> Gates:
    """One set of gates from several tables. A later one goes before an earlier one, number by number."""
    from playtester.report.schema import MEASURED, SAID

    known = [one.name for one in dataclasses.fields(Gates)]
    made: dict[str, Any] = {"at_least": {}, "at_most": {}}
    for table in tables:
        for key, value in table.items():
            match key:
                case "plays" | "wins":
                    low = 1 if key == "plays" else 0
                    if not isinstance(value, int) or isinstance(value, bool) or value < low:
                        raise GatesError(f"gates: `{key}` must be a whole number from {low}, not {value!r}.")
                    made[key] = value
                case "current":
                    if not isinstance(value, bool):
                        raise GatesError(f"gates: `current` must be true or false, not {value!r}.")
                    made[key] = value
                case "without":
                    kinds = (*MEASURED, *SAID)
                    if not isinstance(value, list | tuple) or any(one not in kinds for one in value):
                        there = ", ".join(kinds)
                        raise GatesError(f"gates: `without` cannot be {value!r}.", f"A list of: {there}.")
                    made[key] = tuple(value)
                case "at_least" | "at_most":
                    if not isinstance(value, Mapping) or not all(map(_number, value.values())):
                        raise GatesError(
                            f"gates: `{key}` cannot be {value!r}.", "Such as { enjoyment = 0.5 }."
                        )
                    made[key] |= value
                case _:
                    raise GatesError(f"gates: there is no `{key}`.", f"There is: {', '.join(known)}.")
    gates = Gates(**made)
    if gates.wins > gates.plays:
        raise GatesError(f"gates: {gates.wins} wins in {gates.plays} plays can never be.", "Raise `plays`.")
    return gates


def _missing(gates: Gates, plays: list[Kept]) -> Iterable[str]:
    if len(plays) < gates.plays:
        yield f"{len(plays)} of {gates.plays} plays{' of this version' if gates.current else ''}"
    if not plays:
        return
    won = sum(one.status == "won" for one in plays)
    if won < gates.wins:
        yield f"won {won} of {len(plays)} plays, and {gates.wins} must be"
    yield from dict.fromkeys(
        f"{f['kind'].replace('_', ' ')}: {f['title']}"
        for one in plays
        for f in one.findings
        if f["kind"] in gates.without
    )
    for limits, word in ((gates.at_least, "at least"), (gates.at_most, "at most")):
        for name, limit in limits.items():
            values = [value for one in plays if (value := one.number(name)) is not None]
            if len(values) < len(plays):  # What is not known never passes.
                known = f"known for {len(values)} of {len(plays)} plays"
                yield f"{name}: {known}, and it must be {word} {limit:g}"
                continue
            mean = fmean(values)
            if mean < limit if limits is gates.at_least else mean > limit:
                yield f"{name}: {mean:.2f}, and it must be {word} {limit:g}"


def ready(playtests: Iterable[Playtest], history: str | Path, *, folder: str | Path = ".") -> list[Readiness]:
    """Whether each playtest passes its gates, by what `schedule(..., history=...)` kept.

    With the goal "all", each named goal has to pass by itself. Only whole plays count, and only
    by the agents that the playtest names: other players feel other things.
    Nothing is played.
    """
    from playtester.scheduler import each_goal, seats_of, version_now

    out = []
    for one in (each for playtest in playtests for each in each_goal(playtest, Path(folder))):
        gates = read_gates(one.gates)
        name, seats, error = seats_of(one, Path(folder))
        kept = [k for k in read(Path(folder) / history, name) if k.whole and k.agents in seats]
        if gates.current and not error:
            now = version_now(one, Path(folder), Path(folder) / history)
            kept = [k for k in kept if now and k.version == now]
        plays = kept[-gates.plays :]
        missing = (f"It cannot be played: {error}",) if error else tuple(_missing(gates, plays))
        out.append(Readiness(name, missing, tuple(plays)))
    return out
