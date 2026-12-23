"""One dive shared by two to four people. All plan at once, and the round runs when every station is ready.

The room decides what each person may know. Only `view()` leaves it during a dive, and `view()` holds the
screens of that person's own stations and nothing else about the cave.
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from hush.engine import DIRECTIONS, GEARS, PING_RADIUS, Dive, Gear, Outcome, Station
from hush.env import STATIONS, RefusedError, dive_to_json, order, read_course
from hush.screens import bearing, felt, screen

from crew.cave import CAVES, THE_LAIR, Cave
from crew.ending import ending
from crew.words import only_known_words
from interfaces.serialization import JsonObject

MAX_PEOPLE = 8
NAME_LIMIT = 16
MESSAGE_LIMIT = 200
CHAT_KEPT = 60
AGENT_LINES = 3  # what an agent may say in one round
ROARED = "The vents ROARED. The whole cave shook."
AWAY_AFTER = 20.0  # seconds without a sign of life, after which others may take the stations


class RoomError(ValueError):
    """The request cannot be granted. The text is for the person who made it."""


@dataclass(slots=True)
class Person:
    number: int
    name: str
    seen: float
    agent: bool = False
    since: int = 0  # the last line that was written before this person came
    lines: int = 0
    lost_to: int | None = None  # who took this person's station while they were away


@dataclass(slots=True)
class Plan:
    """What the stations have set for the coming round. Sonar has nothing to set: a ping happens at once."""

    decoy: str | None = None
    gear: Gear = Gear.CRUISE
    course: tuple[str, ...] = ()
    ready: set[Station] = field(default_factory=set)


class Room:
    """Not safe for threads by itself: the server holds one lock around every call."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._cave: Cave = THE_LAIR
        self._level = self._cave.level
        self._people: dict[str, Person] = {}
        self._seats: dict[Station, str | None] = dict.fromkeys(STATIONS)
        self._chat: list[JsonObject] = []
        self._count = 0
        self._line = 0
        self.version = 0
        self._phase = "lobby"
        self._clear()

    def _clear(self) -> None:
        self._dive: Dive = self._cave.begin()
        self._plan = Plan()
        self._story: list[JsonObject] = [{"state": self._state(), "said": []}]
        self._said: list[JsonObject] = []
        self._bump: str | None = None

    # People

    def join(self, name: object, *, agent: bool = False) -> str:
        """The secret by which this person is known from now on. Everybody sees who is an agent."""
        if not isinstance(name, str) or not name.strip():
            raise RoomError("Please give a name.")
        for token in [t for t in self._people if self._is_away(t) and t not in self._seats.values()]:
            del self._people[token]
        if len(self._people) >= MAX_PEOPLE:
            raise RoomError("The submarine is full.")
        self._count += 1
        token = secrets.token_urlsafe(16)
        self._people[token] = Person(self._count, self._free_name(name), self._clock(), agent, self._line)
        self._changed()
        return token

    def _free_name(self, name: str) -> str:
        """Two people with one name could not be told apart, so the second Ann is `Ann 2`."""
        wanted = " ".join(name.split())[:NAME_LIMIT]
        taken = {p.name.casefold() for p in self._people.values()}
        names = (wanted, *(f"{wanted[: NAME_LIMIT - 3]} {n}" for n in range(2, MAX_PEOPLE + 2)))
        return next(n for n in names if n.casefold() not in taken)

    def knows(self, token: object) -> bool:
        return isinstance(token, str) and token in self._people

    def is_agent(self, token: object) -> bool:
        return isinstance(token, str) and token in self._people and self._people[token].agent

    def touch(self, token: str) -> None:
        was_away = self._is_away(token)
        self._people[token].seen = self._clock()
        if was_away:
            self._changed()

    def _is_away(self, token: str) -> bool:
        return self._clock() - self._people[token].seen > AWAY_AFTER

    def sit(self, token: str, station: object) -> None:
        """Take a free station, or one whose holder is away. Again: give it back, but not in a dive.

        A person can take an agent's station at any time. An agent takes only what is really free.
        """
        place = self._station(station)
        holder = self._seats[place]
        if holder == token:
            if self._phase == "dive":
                raise RoomError("You cannot leave your station during a dive.")
            self._seats[place] = None
        elif holder is None or self._gives_way(holder, token):
            if holder is not None:
                self._people[holder].lost_to = self._people[token].number
            self._people[token].lost_to = None
            self._seats[place] = token
            self._plan.ready.discard(place)
        else:
            raise RoomError(f"{self._people[holder].name} is at that station.")
        self._changed()

    def give(self, token: str, station: object, number: object) -> None:
        """Hand a station to somebody else aboard, also in a dive."""
        place = self._station(station)
        if self._seats[place] != token:
            raise RoomError("That is not your station.")
        other = next((t for t, p in self._people.items() if p.number == number), None)
        if other is None or other == token or self._people[other].agent or self._is_away(other):
            raise RoomError("They are not here.")
        self._seats[place] = other
        self._people[other].lost_to = None
        self._plan.ready.discard(place)
        self._changed()

    def _gives_way(self, holder: str, token: str) -> bool:
        if self._people[token].agent:
            return False
        return self._people[holder].agent or self._is_away(holder)

    def leave(self, token: str) -> None:
        """For agents, also in a dive: nobody should have to wait until a stopped program counts as away."""
        for place, holder in self._seats.items():
            if holder == token:
                self._seats[place] = None
                self._plan.ready.discard(place)
        del self._people[token]
        self._changed()

    def start(self, token: str, cave: object = None) -> None:
        """Begin a dive, also after the last one. Without the name of a cave it is the last one again."""
        if cave is not None and (not isinstance(cave, str) or cave not in CAVES):
            raise RoomError("There is no such cave.")
        if self._phase == "dive":
            raise RoomError("The dive has begun.")
        if token not in self._seats.values():
            raise RoomError("Take a station first.")
        if empty := [s.value for s in STATIONS if self._seats[s] is None]:
            names = ", ".join(empty)
            raise RoomError(f"Nobody is at: {names}. One person can take several stations.")
        if isinstance(cave, str):
            self._cave = CAVES[cave]
            self._level = self._cave.level
        self._phase = "dive"
        self._clear()
        self._let_agents_speak()
        self._changed()

    def say(self, token: str, text: object) -> None:
        if not isinstance(text, str) or not text.strip():
            raise RoomError("There is nothing to say.")
        person = self._people[token]
        if person.agent and person.lines >= AGENT_LINES:
            raise RoomError(f"An agent may say {AGENT_LINES} things in a round.")
        person.lines += 1
        self._line += 1
        said = text.strip()[:MESSAGE_LIMIT]
        self._chat.append(
            {
                "line": self._line,
                "number": person.number,
                "name": person.name,
                "text": said,
                "agent": person.agent,
            }
        )
        # The replay keeps what was said in each round, and the list on the page only the latest.
        self._said = [*self._said, self._chat[-1]][-CHAT_KEPT:]
        self._chat = self._chat[-CHAT_KEPT:]
        self._changed()

    def _let_agents_speak(self) -> None:
        for person in self._people.values():
            person.lines = 0

    # Orders

    def ping(self, token: str) -> None:
        self._at(token, Station.SONAR)
        if Station.SONAR in self._plan.ready:
            raise RoomError("You are ready. Take that back first.")
        try:
            self._dive = order(self._level, self._dive, "ping")
        except RefusedError as error:
            raise RoomError(f"No: {error}.") from error
        self._changed()

    def plan(self, token: str, station: object, value: object) -> None:
        """Set a decoy direction or None, a gear, or a course. Changing a plan takes back `ready`."""
        place = self._station(station)
        self._at(token, place)
        match place:
            case Station.SONAR:
                raise RoomError("Sonar plans nothing. It listens, or pings.")
            case Station.CHART:
                if value is not None and (not isinstance(value, str) or value not in DIRECTIONS):
                    raise RoomError("A decoy goes up, down, left or right.")
                if value is not None and not self._dive.decoys:
                    raise RoomError("There are no decoys left.")
                self._plan.decoy = value
            case Station.ENGINE:
                self._set_gear(value)
            case Station.HELM:
                self._plan.course = self._course(value)
        self._plan.ready.discard(place)
        self._changed()

    def _set_gear(self, value: object) -> None:
        if not isinstance(value, str) or value not in tuple(Gear):
            raise RoomError("The gears are silent, cruise and sprint.")
        gear = Gear(value)
        if GEARS[gear].battery > self._dive.battery:
            raise RoomError(f"The battery is too low to {gear.value}.")
        self._plan.gear = gear
        if len(self._plan.course) > GEARS[gear].steps:
            # The helm agreed to a longer course than this gear allows, so it has to look again.
            self._plan.course = self._plan.course[: GEARS[gear].steps]
            self._plan.ready.discard(Station.HELM)

    def _course(self, value: object) -> tuple[str, ...]:
        try:
            course = read_course(value)
        except RefusedError as error:
            raise RoomError(f"No: {error}.") from error
        if len(course) > GEARS[self._plan.gear].steps:
            gear = self._plan.gear
            raise RoomError(f"{gear.value.capitalize()} allows {GEARS[gear].steps} steps.")
        if course:
            x, y = self._dive.sub
            dx, dy = DIRECTIONS[course[0]]
            if self._level.is_rock((x + dx, y + dy)):
                raise RoomError(f"There is rock {_side(course[0])} you. The porthole shows it.")
        return course

    def ready(self, token: str, station: object, *, is_ready: bool) -> None:
        """When the last station is ready, the round runs."""
        place = self._station(station)
        self._at(token, place)
        if is_ready:
            self._plan.ready.add(place)
        else:
            self._plan.ready.discard(place)
        if len(self._plan.ready) == len(STATIONS):
            self._run_round()
        self._changed()

    def _run_round(self) -> None:
        plan = self._plan
        dive = order(self._level, self._dive, "listen")
        dive = order(self._level, dive, f"decoy_{plan.decoy}" if plan.decoy else "hold")
        dive = order(self._level, dive, plan.gear.value)
        self._dive = self._cave.steer(dive, plan.course)
        self._story.append({"state": self._state(), "said": self._said})
        self._said = []
        self._let_agents_speak()
        # The submarine stopped before the step that hit the rock.
        done = len(self._dive.sub_path) - 1
        self._bump = plan.course[done] if "bump" in self._dive.events else None
        gear = plan.gear if GEARS[plan.gear].battery <= self._dive.battery else Gear.SILENT
        self._plan = Plan(gear=gear)
        if self._dive.outcome is not Outcome.PLAYING:
            self._phase = "over"

    # What people may see

    def view(self, token: str) -> JsonObject:
        mine = [s for s in STATIONS if self._seats[s] == token]
        diving = self._phase == "dive"
        view: JsonObject = {
            "version": self.version,
            "phase": self._phase,
            "you": self._people[token].number,
            "people": [
                {"number": p.number, "name": p.name, "away": self._is_away(t), "agent": p.agent}
                for t, p in self._people.items()
            ],
            "seats": {
                s.value: None if holder is None else self._people[holder].number
                for s, holder in self._seats.items()
            },
            "mine": [s.value for s in mine],
            "lost_to": self._people[token].lost_to,
            "chat": self._chat,
            "cave": {"title": self._cave.title, "about": self._cave.about},
        }
        if self._people[token].agent:
            # It works for somebody who may not be in the room. It is sent no names, nothing that was said
            # before people could see that it is here, and of the rest only the words of the dive.
            view["people"] = [{k: v for k, v in p.items() if k != "name"} for p in view["people"]]
            view["chat"] = [
                {"line": c["line"], "number": c["number"], "text": only_known_words(c["text"])}
                for c in self._chat
                if c["line"] > self._people[token].since
            ]
        if diving:
            view |= {
                # The round is no secret: everybody aboard can count.
                "round": len(self._story),
                "ready": [s.value for s in STATIONS if s in self._plan.ready],
                "rescued": self._dive.rescued,  # nobody aboard could miss it
                "divers": len(self._level.divers),
                "felt": [*felt(self._dive), *([ROARED] if self._roared() else [])],
                "events": [*self._dive.events, *(["roar"] if self._roared() else [])],
                "screens": {s.value: self._screen(s) for s in mine},
            }
        if self._phase == "over":
            view["outcome"] = self._dive.outcome.value
            view["ending"] = ending([part["state"] for part in self._story])
        return view

    def _roared(self) -> bool:
        return any(sound.source == "vent" for sound in self._dive.sounds)

    def _state(self) -> JsonObject:
        state = dive_to_json(self._level, self._dive)
        if self._cave.vents:
            state["vents"] = [list(cell) for cell in self._cave.vents]
        return state

    def story(self) -> list[JsonObject]:
        """Every state of the dive that has ended, and what was said before each. Never during a dive."""
        if self._phase != "over":
            raise RoomError("The dive is not over yet.")
        return self._story

    def _screen(self, station: Station) -> JsonObject:
        """The same knowledge as `hush.screens`, in pieces that a page can draw."""
        dive, plan = self._dive, self._plan
        match station:
            case Station.SONAR:
                return self._sonar()
            case Station.CHART:
                return {
                    "chart": list(self._level.chart),
                    "divers": [list(c) for c in dive.divers],
                    "lair": list(self._level.lair),
                    "exit": list(self._level.exit),
                    "decoys": dive.decoys,
                    "decoy": plan.decoy,
                    "vents": [list(cell) for cell in self._cave.vents],
                }
            case Station.ENGINE:
                return {
                    "air": dive.air,
                    "battery": dive.battery,
                    "hull": dive.hull,
                    "gear": plan.gear.value,
                    "gears": [
                        {"name": g.value, "steps": s.steps, "loudness": s.loudness, "battery": s.battery}
                        for g, s in GEARS.items()
                    ],
                    "sounds": [
                        {"source": s.source, "loudness": s.loudness}
                        for s in dive.sounds
                        if s.source != "vent"
                    ],
                    "roar": self._cave.next_roar(dive),
                    "expected": self._cave.expected(dive),
                }
            case Station.HELM:
                x, y = dive.sub
                return {
                    "at": [x, y],
                    "rock": [
                        name for name, (i, j) in DIRECTIONS.items() if self._level.is_rock((x + i, y + j))
                    ],
                    "gear": plan.gear.value,
                    "steps": GEARS[plan.gear].steps,
                    "course": list(plan.course),
                    "bump": f"Rock {_side(self._bump)} ({x},{y}) stopped us." if self._bump else None,
                }

    def _sonar(self) -> JsonObject:
        dive = self._dive
        x, y = dive.sub
        away = [dive.beast[0] - x, dive.beast[1] - y]
        text = screen(self._level, without_echo(dive), Station.SONAR)
        heard: JsonObject = {"text": text, "pinged": dive.pinged}
        if dive.pinged:
            reach = range(-PING_RADIUS, PING_RADIUS + 1)
            rows = [
                "".join("#" if self._level.is_rock((x + i, y + j)) else "." for i in reach) for j in reach
            ]
            return heard | {"hears": "clear", "beast": away, "mood": dive.mood.value, "echo": rows}
        match dive.ran:
            case Gear.SILENT:
                return heard | {"hears": "clear", "beast": away, "mood": dive.mood.value}
            case Gear.CRUISE:
                return heard | {"hears": "noisy", "bearing": bearing(dive.sub, dive.beast)}
            case Gear.SPRINT:
                return heard | {"hears": "deaf"}

    # Small things

    def _station(self, value: object) -> Station:
        if not isinstance(value, str) or value not in tuple(Station):
            raise RoomError("There is no such station.")
        return Station(value)

    def _at(self, token: str, station: Station) -> None:
        if self._phase != "dive":
            raise RoomError("There is no dive now.")
        if self._seats[station] != token:
            raise RoomError("That is not your station.")

    def _changed(self) -> None:
        self.version += 1


def _side(direction: str) -> str:
    return {"up": "above", "down": "below"}.get(direction, f"to the {direction} of")


def without_echo(dive: Dive) -> Dive:
    """The hydrophone's line alone: the echo is drawn, so its picture in letters is not needed."""
    return replace(dive, pinged=False)
