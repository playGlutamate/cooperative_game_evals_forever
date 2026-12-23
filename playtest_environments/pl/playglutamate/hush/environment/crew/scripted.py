"""Three crew mates without a model, for somebody who dives alone.

Each mate sees what a person at its station would see, `Room.view()`, and nothing else. The rest it has heard:
every fact passes from mate to mate as a spoken line. They report and carry out orders. What to do about the
beast they leave to the player.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise, permutations
from typing import ClassVar

from hush.engine import (
    DECOY_LOUDNESS,
    DECOY_RANGE,
    DIRECTIONS,
    GEARS,
    WINCH_LOUDNESS,
    Cell,
    Gear,
    Station,
)

from interfaces.serialization import JsonObject

LONGEST_COURSE = max(spec.steps for spec in GEARS.values())
QUIET_PLEASE = 4  # rounds without a clear sound, after which Sonar asks for one
MOODS = {
    "asleep": "asleep",
    "hunting": "HUNTING",
    "searching": "searching, it lost the sound",
    "returning": "swimming home",
    "stunned": "chewing, it will not move yet",
}
POSITION = re.compile(r"\bAt \((\d+),(\d+)\)")
ROCK = re.compile(r"\bRock ([a-z, ]+)")
OFFSET = re.compile(r"\bIt is ((?:\d+ (?:left|right|up|down)(?: and )?)+|right here)")
STEPS_LEFT = re.compile(r"\b(\d+) steps to go")
COURSE = re.compile(r"\bHelm: ([a-z, ]+)")
NAMED = re.compile(r"\b(left|right|up|down)\b")
PART = re.compile(r"(\d+) (left|right|up|down)")


@dataclass(frozen=True, slots=True)
class Line:
    """Something said aloud. After a ping, Sonar also reads out the rock around the submarine, row by row."""

    station: Station
    text: str
    echo: tuple[str, ...] = ()


def together(words: Iterable[str]) -> str:
    *most, last = words
    return f"{', '.join(most)} and {last}" if most else last


def step(cell: Cell, direction: str) -> Cell:
    dx, dy = DIRECTIONS[direction]
    return cell[0] + dx, cell[1] + dy


def said_position(text: str) -> Cell | None:
    found = POSITION.search(text)
    return (int(found[1]), int(found[2])) if found else None


def said_offset(text: str) -> Cell | None:
    """How far away the beast is, from a line such as `It is 5 right and 2 down of us.`"""
    found = OFFSET.search(text)
    if not found:
        return None
    x = y = 0
    for count, direction in PART.findall(found[1]):
        dx, dy = DIRECTIONS[direction]
        x, y = x + dx * int(count), y + dy * int(count)
    return x, y


def said_course(text: str) -> tuple[str, ...] | None:
    found = COURSE.search(text)
    return tuple(NAMED.findall(found[1])) if found else None


class Mate:
    """`hear` is the only way in for what other stations know."""

    station: ClassVar[Station]

    def hear(self, line: Line) -> None:
        """By default a mate does its own work and needs nothing from the others."""

    def report(self, screen: JsonObject) -> str:
        """What this station sees as a round begins. It is also called for the player's own station."""
        return ""


class Sonar(Mate):
    station = Station.SONAR

    def __init__(self) -> None:
        self._unclear = 0

    def report(self, screen: JsonObject) -> str:
        if screen["hears"] == "clear":
            self._unclear = 0
            return f"{where(screen['beast'])}, {MOODS[screen['mood']]}."
        self._unclear += 1
        if screen["hears"] == "deaf":
            return "I hear only our own engine."
        wish = ""
        if self._unclear % QUIET_PLEASE == 0:
            wish = " One silent round, and I can tell you how far."
        return f"The beast is somewhere {screen['bearing']}.{wish}"

    def echo(self, screen: JsonObject) -> str:
        return f"Echo! {where(screen['beast'])}, {MOODS[screen['mood']]}. Chart, this is the real rock."


def where(offset: Sequence[int]) -> str:
    dx, dy = offset
    parts = [f"{abs(dx)} {'right' if dx > 0 else 'left'}"] if dx else []
    parts += [f"{abs(dy)} {'down' if dy > 0 else 'up'}"] if dy else []
    return f"It is {' and '.join(parts)} of us" if parts else "It is right here"


class Chart(Mate):
    """Plans on the old chart, and corrects it with the rock that others tell about."""

    station = Station.CHART

    def __init__(self) -> None:
        self.at: Cell | None = None
        self._rock: set[Cell] = set()  # what others have told
        self._told: set[Cell] = set()  # what this mate has told
        self._beast: Cell | None = None
        self._first = True

    def hear(self, line: Line) -> None:
        if at := said_position(line.text):
            self.at = at
            if found := ROCK.search(line.text):
                self._rock |= {step(at, name) for name in NAMED.findall(found[1])}
        if line.station is Station.SONAR and self.at:
            offset = said_offset(line.text)
            self._beast = (self.at[0] + offset[0], self.at[1] + offset[1]) if offset else None
            reach = len(line.echo) // 2
            for y, row in enumerate(line.echo):
                for x, mark in enumerate(row):
                    if mark == "#":
                        self._rock.add((self.at[0] + x - reach, self.at[1] + y - reach))

    def advise(self, screen: JsonObject) -> str:
        """The next steps of the shortest way on the chart, as far as others have corrected it."""
        if self.at is None:
            return "Helm, where are we?"
        news = sorted(self.collapsed(screen) - self._told)
        self._told |= set(news)
        said = []
        if news:
            cells = together(f"({x},{y})" for x, y in news)
            said.append(f"My chart shows water at {cells}. That has COLLAPSED.")
        if self._first:
            self._first = False
            x, y = screen["exit"]
            said.append(f"I have {len(screen['divers'])} divers, and the way out at ({x},{y}).")
        if self._beast:
            home = ", its lair" if list(self._beast) == screen["lair"] else ""
            said.append(f"On my chart the beast is at ({self._beast[0]},{self._beast[1]}){home}.")
        route = self.route(screen)
        if route is None:
            return " ".join([*said, "I see no way through."])
        said.append(f"Helm: {', '.join(route[:LONGEST_COURSE])}. {len(route)} steps to go.")
        cell = self.at
        for number, direction in enumerate(route[:LONGEST_COURSE], 1):
            cell = step(cell, direction)
            if list(cell) in screen["divers"]:
                said.append(f"A diver in {number}: the winch is {WINCH_LOUDNESS} loud!")
                break
        return " ".join(said)

    def collapsed(self, screen: JsonObject) -> set[Cell]:
        """Water on the chart that is rock, as far as anybody has said."""
        chart = screen["chart"]
        inside = {(x, y) for x, y in self._rock if 0 <= y < len(chart) and 0 <= x < len(chart[0])}
        return {(x, y) for x, y in inside if chart[y][x] == "."}

    def notes(self, screen: JsonObject) -> JsonObject:
        """What a player at the chart has heard, for the pencil marks on it."""
        return {
            "at": list(self.at) if self.at else None,
            "beast": list(self._beast) if self._beast else None,
            "collapsed": [list(cell) for cell in sorted(self.collapsed(screen))],
        }

    def route(self, screen: JsonObject) -> tuple[str, ...] | None:
        """Over every diver that is still out there, then to the way out."""
        divers = [(x, y) for x, y in screen["divers"]]
        stops = [self.at, *divers, tuple(screen["exit"])]
        ways = {a: self._ways(screen["chart"], a) for a in stops[:-1]}
        best: tuple[str, ...] | None = None
        for middle in permutations(divers):
            order = [self.at, *middle, stops[-1]]
            legs = [ways[a].get(b) for a, b in pairwise(order)]
            if any(leg is None for leg in legs):
                continue
            whole = tuple(name for leg in legs if leg for name in leg)
            if best is None or len(whole) < len(best):
                best = whole
        return best

    def _ways(self, chart: Sequence[str], start: Cell | None) -> dict[Cell, tuple[str, ...]]:
        assert start is not None
        found: dict[Cell, tuple[str, ...]] = {start: ()}
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            for name in DIRECTIONS:
                ahead = step(cell, name)
                if ahead not in found and self._is_water(chart, ahead):
                    found[ahead] = (*found[cell], name)
                    queue.append(ahead)
        return found

    def _is_water(self, chart: Sequence[str], cell: Cell) -> bool:
        x, y = cell
        inside = 0 <= y < len(chart) and 0 <= x < len(chart[0])
        return inside and chart[y][x] == "." and cell not in self._rock

    def decoy(self, screen: JsonObject, direction: str) -> str:
        if self.at is None:
            return f"Decoy {direction}, loaded."
        cell, flown = self.at, 0
        while flown < DECOY_RANGE and self._is_water(screen["chart"], ahead := step(cell, direction)):
            cell, flown = ahead, flown + 1
        if not flown:
            return f"Decoy {direction}? That is rock. It would ring right here."
        x, y = cell
        return f"Decoy {direction}: it will ring at ({x},{y}), {DECOY_LOUDNESS} loud, for two rounds."


class Engine(Mate):
    station = Station.ENGINE

    def __init__(self) -> None:
        self._beast: Cell | None = None
        self._steps = 0

    def hear(self, line: Line) -> None:
        if line.station is Station.SONAR:
            self._beast = said_offset(line.text)
        if found := STEPS_LEFT.search(line.text):
            self._steps = int(found[1])

    def report(self, screen: JsonObject) -> str:
        return f"Air for {screen['air']} rounds, battery {screen['battery']}, hull {screen['hull']} of 2."

    def advise(self, screen: JsonObject) -> str:
        """Sets what Chart and Sonar said against the gauges."""
        said = [self.report(screen)]
        if self._steps:
            rounds = -(-self._steps // GEARS[Gear.CRUISE].steps)
            said.append(f"Cruising there takes {rounds}.")
        if self._beast is not None:
            away = abs(self._beast[0]) + abs(self._beast[1])
            said.append(f"The beast is {away} away, and {Gear.CRUISE} carries {GEARS[Gear.CRUISE].loudness}.")
        return " ".join(said)


class Helm(Mate):
    """Steers as Chart says, as far as the gear allows."""

    station = Station.HELM

    def __init__(self) -> None:
        self.course: tuple[str, ...] = ()

    def hear(self, line: Line) -> None:
        if (course := said_course(line.text)) is not None:
            self.course = course

    def report(self, screen: JsonObject) -> str:
        x, y = screen["at"]
        rock = f" Rock {together(screen['rock'])}." if screen["rock"] else " Water all around."
        bump = "We hit rock! " if screen["bump"] else ""
        return f"{bump}At ({x},{y}).{rock}"
