"""HUSH as a `GameEnvironment`: four stations act in turn, then the world moves."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from hush.engine import (
    AIR,
    DIRECTIONS,
    GEARS,
    Dive,
    Gear,
    Level,
    Mood,
    Outcome,
    Sound,
    Station,
    begin,
    fire_decoy,
    load_level,
    ping,
    steer,
)
from interfaces.environment import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

ENVIRONMENT_ID = "playglutamate/hush"
ENVIRONMENT_VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parent.parent
THE_CAVE = ROOT / "levels" / "the_cave.txt"
STATIONS = tuple(Station)
SHOTS = {f"decoy_{name}": name for name in DIRECTIONS}
ORDERS: dict[Station, tuple[str, ...]] = {
    Station.SONAR: ("ping", "listen"),
    Station.CHART: ("hold", *SHOTS),
    Station.ENGINE: tuple(g.value for g in Gear),
    Station.HELM: ("steer",),
}
STATUSES = {
    Outcome.PLAYING: Status.PLAYING,
    Outcome.WON: Status.WON,
    Outcome.SUNK: Status.LOST,
    Outcome.NO_AIR: Status.LOST,
}


class RefusedError(ValueError):
    """The order cannot be carried out now. Nothing has changed."""


def read_course(value: object) -> tuple[str, ...]:
    """A list of directions, or one string with spaces or commas between them. Empty means stay."""
    names = value.replace(",", " ").split() if isinstance(value, str) else value
    if not isinstance(names, list | tuple) or not all(isinstance(n, str) for n in names):
        raise RefusedError("a course is a list of directions")
    course = tuple(n.lower() for n in names)
    if course == ("stay",):
        return ()
    if unknown := [n for n in course if n not in DIRECTIONS]:
        raise RefusedError(f"unknown direction {unknown[0]!r}: use {', '.join(DIRECTIONS)}, or stay")
    return course


def order(level: Level, dive: Dive, name: str, args: JsonObject | None = None) -> Dive:
    """One station's order. Raises `RefusedError` if it is not that station's turn or it cannot be done."""
    if dive.outcome is not Outcome.PLAYING:
        raise RefusedError("the dive is over")
    if name not in ORDERS[dive.station]:
        raise RefusedError(f"it is the {dive.station.value} station's turn")
    match name:
        case "ping":
            if dive.pinged:
                raise RefusedError("the sonar can ping once a round")
            return ping(dive)
        case "listen":
            return replace(dive, station=Station.CHART)
        case "hold":
            return replace(dive, station=Station.ENGINE)
        case "steer":
            course = read_course((args or {}).get("course", ()))
            if len(course) > GEARS[dive.gear].steps:
                raise RefusedError(
                    f"{dive.gear.value} allows at most {GEARS[dive.gear].steps} steps, not {len(course)}"
                )
            return steer(level, dive, course)
        case shot if shot in SHOTS:
            if not dive.decoys:
                raise RefusedError("there are no decoys left")
            return replace(fire_decoy(level, dive, SHOTS[shot]), station=Station.ENGINE)
        case gear:
            chosen = Gear(gear)
            if GEARS[chosen].battery > dive.battery:
                raise RefusedError(f"{gear} needs {GEARS[chosen].battery} battery; {dive.battery} is left")
            return replace(dive, gear=chosen, station=Station.HELM)


def dive_to_json(level: Level, dive: Dive) -> JsonObject:
    return {
        "grid": list(level.grid),
        "chart": list(level.chart),
        "start": list(level.start),
        "lair": list(level.lair),
        "exit": list(level.exit),
        "all_divers": [list(c) for c in level.divers],
        "round": AIR - dive.air + 1,
        "station": dive.station.value,
        "sub": list(dive.sub),
        "beast": list(dive.beast),
        "mood": dive.mood.value,
        "target": list(dive.target) if dive.target else None,
        "stunned": dive.stunned,
        "gear": dive.gear.value,
        "ran": dive.ran.value,
        "pinged": dive.pinged,
        "divers": [list(c) for c in dive.divers],
        "rescued": dive.rescued,
        "air": dive.air,
        "battery": dive.battery,
        "hull": dive.hull,
        "decoys": dive.decoys,
        "decoy": list(dive.decoy) if dive.decoy else None,
        "decoy_left": dive.decoy_left,
        "outcome": dive.outcome.value,
        "status": STATUSES[dive.outcome].value,
        "sub_path": [list(c) for c in dive.sub_path],
        "beast_path": [list(c) for c in dive.beast_path],
        "trail": [list(c) for c in dive.trail],
        "sounds": [{"source": s.source, "at": list(s.at), "loudness": s.loudness} for s in dive.sounds],
        "events": list(dive.events),
    }


def _cells(values: list[list[int]]) -> tuple[tuple[int, int], ...]:
    return tuple((x, y) for x, y in values)


def dive_from_json(data: JsonObject) -> tuple[Level, Dive]:
    level = Level(
        grid=tuple(data["grid"]),
        chart=tuple(data["chart"]),
        start=_cells([data["start"]])[0],
        lair=_cells([data["lair"]])[0],
        exit=_cells([data["exit"]])[0],
        divers=_cells(data["all_divers"]),
    )
    dive = Dive(
        sub=_cells([data["sub"]])[0],
        beast=_cells([data["beast"]])[0],
        mood=Mood(data["mood"]),
        target=_cells([data["target"]])[0] if data["target"] else None,
        stunned=data["stunned"],
        station=Station(data["station"]),
        gear=Gear(data["gear"]),
        ran=Gear(data["ran"]),
        pinged=data["pinged"],
        divers=_cells(data["divers"]),
        rescued=data["rescued"],
        air=data["air"],
        battery=data["battery"],
        hull=data["hull"],
        decoys=data["decoys"],
        decoy=_cells([data["decoy"]])[0] if data["decoy"] else None,
        decoy_left=data["decoy_left"],
        outcome=Outcome(data["outcome"]),
        sub_path=_cells(data["sub_path"]),
        beast_path=_cells(data["beast_path"]),
        trail=_cells(data["trail"]),
        sounds=tuple(Sound(s["source"], _cells([s["at"]])[0], s["loudness"]) for s in data["sounds"]),
        events=tuple(data["events"]),
    )
    return level, dive


class HushEnv(GameEnvironment):
    """An order that is out of turn or impossible changes nothing and says why in `message`."""

    def __init__(self, level: Path = THE_CAVE) -> None:
        self._start = load_level(level)
        self.level = self._start
        self.dive = begin(self.level)

    def reset(self, seed: int = 0) -> JsonObject:
        """The cave has no randomness, so the seed is accepted and ignored."""
        self.level = self._start
        self.dive = begin(self.level)
        return self.state()

    def step(self, action: Action) -> StepResult:
        if action.name not in self.action_names():
            raise ValueError(f"unknown action {action.name!r}")
        try:
            self.dive = order(self.level, self.dive, action.name, action.args)
        except RefusedError as error:
            return StepResult(self.state(), self.status(), changed=False, message=str(error))
        return StepResult(self.state(), self.status(), changed=True)

    def state(self) -> JsonObject:
        return dive_to_json(self.level, self.dive)

    def load_state(self, state: JsonObject) -> None:
        self.level, self.dive = dive_from_json(state)

    def status(self) -> Status:
        return STATUSES[self.dive.outcome]

    def action_names(self) -> tuple[str, ...]:
        return tuple(name for names in ORDERS.values() for name in names)

    def render_png(self) -> bytes:
        from hush.render import render_png

        return render_png(self.state())
