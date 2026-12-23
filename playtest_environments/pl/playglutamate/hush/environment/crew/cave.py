"""The caves that a crew can dive in, and what a cave may add to the rules.

`hush/engine.py` stays as it is, since recorded attempts were made with it. A cave with vents adds one thing:
every few rounds they all roar, as loud as a decoy, and the beast goes for what is loudest where it is.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from hush.engine import (
    AIR,
    DECOY_LOUDNESS,
    DECOYS,
    Cell,
    Dive,
    Level,
    Sound,
    begin,
    distance,
    load_level,
    parse_level,
)
from hush.env import THE_CAVE, order

HERE = Path(__file__).resolve().parent / "caves"
VENT_LOUDNESS = DECOY_LOUDNESS


@dataclass(frozen=True, slots=True)
class Cave:
    name: str
    title: str
    about: str
    level: Level
    vents: tuple[Cell, ...] = ()
    roars: tuple[int, ...] = ()  # the rounds in which the vents roar
    due: tuple[int, ...] = ()  # when they were expected to, until the round before
    decoys: int = DECOYS

    def begin(self) -> Dive:
        return replace(begin(self.level), decoys=self.decoys)

    def roars_now(self, dive: Dive) -> bool:
        return _round(dive) in self.roars

    def next_roar(self, dive: Dive) -> int | None:
        """In how many rounds the vents roar, as the gauge has it. 0 is the round that is being planned.

        A roar may come off the beat. The gauge knows that only in the round before.
        """
        now = _round(dive)
        for roar, due in zip(self.roars, self.due, strict=True):
            if roar >= now:
                return roar - now if roar - now <= 1 else due - now
        return None

    def expected(self, dive: Dive) -> int | None:
        """What the gauge would show if the next roar kept to the beat. Only when it jumps."""
        now = _round(dive)
        off = (due for roar, due in zip(self.roars, self.due, strict=True) if roar - now == 1 and roar != due)
        return next((due - now for due in off), None)

    def steer(self, dive: Dive, course: tuple[str, ...]) -> Dive:
        """The helm's order, and with it the whole round.

        The beast heeds only the loudest sound, so the engine is given the nearest of the vents and the decoy,
        which are equally loud. The others are written down afterwards, for whoever draws the round.
        """
        args = {"course": list(course)}
        if not self.roars_now(dive):
            return order(self.level, dive, "steer", args)
        ringing = [("vent", cell) for cell in self.vents]
        if dive.decoy:
            ringing.append(("decoy", dive.decoy))
        nearest = min(reversed(ringing), key=lambda sound: distance(sound[1], dive.beast))[1]
        after = order(self.level, replace(dive, decoy=nearest), "steer", args)
        others = tuple(s for s in after.sounds if s.source != "decoy")
        roar = tuple(Sound(source, cell, VENT_LOUDNESS) for source, cell in ringing)
        return replace(after, sounds=others + roar, decoy=dive.decoy if after.decoy_left else None)


def _round(dive: Dive) -> int:
    return AIR - dive.air + 1


def parse_cave(text: str) -> tuple[Level, tuple[Cell, ...]]:
    """A level as `hush.engine` reads it, in which V is a vent in open water."""
    rows = [line for line in text.splitlines() if line and not line.startswith(";")]
    vents = tuple((x, y) for y, row in enumerate(rows) for x, mark in enumerate(row) if mark == "V")
    return parse_level("\n".join(rows).replace("V", ".")), vents


def _kettle() -> Cave:
    level, vents = parse_cave((HERE / "the_kettle.txt").read_text(encoding="utf-8"))
    about = "No decoys. Instead, vents that roar about every fifth round, and the beast goes to look."
    return Cave(
        "the_kettle", "The Kettle", about, level, vents, roars=(5, 10, 14, 19), due=(5, 10, 15, 19), decoys=0
    )


THE_LAIR = Cave(
    "the_cave", "The Cave", "Three decoys, and a beast asleep in the middle.", load_level(THE_CAVE)
)
CAVES = {cave.name: cave for cave in (THE_LAIR, _kettle())}
