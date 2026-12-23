"""One dive for one person and three scripted mates. The rules of who may know what are the room's."""

from __future__ import annotations

from hush.engine import DIRECTIONS, GEARS, HULL, Gear, Station, distances
from hush.env import STATIONS, dive_from_json

from crew.room import Room, RoomError
from crew.scripted import Chart, Engine, Helm, Line, Mate, Sonar
from interfaces.serialization import JsonObject

NAMES = {Station.SONAR: "Sonar", Station.CHART: "Chart", Station.ENGINE: "Engine", Station.HELM: "Helm"}


class Alone:
    """The player has one station. For the other three they ask, and the mates there answer."""

    def __init__(self, station: object, cave: object = None) -> None:
        if not isinstance(station, str) or station not in tuple(Station):
            raise RoomError("There is no such station.")
        self.mine = Station(station)
        self.room = Room(clock=lambda: 0.0)
        self._sonar, self._chart, self._engine, self._helm = Sonar(), Chart(), Engine(), Helm()
        self._mates: tuple[Mate, ...] = (self._sonar, self._chart, self._engine, self._helm)
        self._keys = {s: self.room.join(NAMES[s]) for s in STATIONS}
        for place, key in self._keys.items():
            self.room.sit(key, place.value)
        self.room.start(self._keys[self.mine], cave)
        self._stay = False
        self._brief()

    # What the player does

    def ping(self) -> None:
        """The player's own ping, or one that they ask of Sonar."""
        if self.mine is not Station.SONAR:
            self._say(self.mine, "Sonar, ping!")
        self.room.ping(self._keys[Station.SONAR])
        screen = self._screen(Station.SONAR)
        self._say(Station.SONAR, self._sonar.echo(screen), tuple(screen["echo"]))
        self._way()

    def decoy(self, direction: object) -> None:
        if direction is not None and (not isinstance(direction, str) or direction not in DIRECTIONS):
            raise RoomError("A decoy goes up, down, left or right.")
        self.room.plan(self._keys[Station.CHART], "chart", direction)
        if self.mine is not Station.CHART:
            self._say(self.mine, f"Chart, decoy {direction}!" if direction else "Chart, no decoy.")
            screen = self._screen(Station.CHART)
            answer = self._chart.decoy(screen, direction) if direction else "Holding it back."
            self._say(Station.CHART, answer)

    def gear(self, gear: object) -> None:
        self.room.plan(self._keys[Station.ENGINE], "engine", gear)
        if self.mine is not Station.ENGINE:
            spec = GEARS[Gear(str(gear))]
            self._say(self.mine, f"Engine, {gear}!")
            steps = "1 step" if spec.steps == 1 else f"{spec.steps} steps"
            answer = f"{str(gear).capitalize()}: {steps}, {spec.loudness} loud, battery {spec.battery}."
            self._say(Station.ENGINE, answer)
        if self.mine is not Station.HELM:
            self._steer()

    def stay(self, stay: object) -> None:
        if self.mine is Station.HELM:
            raise RoomError("You are at the helm. Plot no course to stay.")
        self._stay = bool(stay)
        self._say(self.mine, "Helm, stay here." if self._stay else "Helm, go on.")
        self._say(Station.HELM, "Holding still." if self._stay else "Under way again.")
        self._steer()

    def go(self, course: object = ()) -> None:
        """Run the round. At the helm `course` is the player's own, at the chart the way they call."""
        if self.mine is Station.HELM:
            self.room.plan(self._keys[Station.HELM], "helm", course)
        elif self.mine is Station.CHART:
            self._call(course)
        for place, key in self._keys.items():
            self.room.ready(key, place.value, is_ready=True)
        self._stay = False
        if self.diving:
            self._brief()

    def _call(self, course: object) -> None:
        names = course if isinstance(course, list) else []
        if not all(isinstance(name, str) and name in DIRECTIONS for name in names):
            raise RoomError("A way is a list of directions.")
        self._say(Station.CHART, f"Helm: {', '.join(names)}." if names else "Helm, stay here.")
        self._helm.course = tuple(names)
        self._steer()

    # What the player sees

    @property
    def diving(self) -> bool:
        return bool(self.room.view(self._keys[self.mine])["phase"] == "dive")

    def view(self) -> JsonObject:
        seen = self.room.view(self._keys[self.mine])
        if seen["phase"] == "dive":
            seen["orders"] = self._orders()
            if self.mine is Station.CHART:
                seen["notes"] = self._chart.notes(self._screen(Station.CHART))
        else:
            seen["ending"] = self._ending()
        return seen

    def _ending(self) -> str:
        """How close it was, which is what makes somebody dive again."""
        states = [part["state"] for part in self.room.story()]
        last, rounds, aboard = states[-1], len(states) - 1, len(states[-1]["all_divers"])
        if last["status"] == "won":
            return f"Out in {rounds} rounds, with {last['hull']} of {HULL} hull plates."
        if last["divers"]:
            return f"{last['rescued']} of {aboard} divers aboard after {rounds} rounds."
        level, _ = dive_from_json(last)
        steps = distances(level, level.exit)[tuple(last["sub"])]
        return f"All {aboard} divers aboard, {steps} step{'' if steps == 1 else 's'} from the way out."

    def _orders(self) -> JsonObject:
        """What the mates have been asked to do, so that the page can show it on their buttons."""
        sonar, chart, engine = (self._screen(s) for s in (Station.SONAR, Station.CHART, Station.ENGINE))
        return {
            "pinged": sonar["pinged"],
            "decoy": chart["decoy"],
            "decoys": None if chart["vents"] else chart["decoys"],  # none to be had, not none left
            "gear": engine["gear"],
            # Which buttons work, and not the number behind it: that is for Engine to say.
            "gears": [g["name"] for g in engine["gears"] if g["battery"] <= engine["battery"]],
            "stay": self._stay,
        }

    # What the mates do

    def _screen(self, station: Station) -> JsonObject:
        screen: JsonObject = self.room.view(self._keys[station])["screens"][station.value]
        return screen

    def _say(self, station: Station, text: str, echo: tuple[str, ...] = ()) -> None:
        self.room.say(self._keys[station], text)
        for mate in self._mates:
            mate.hear(Line(station, text, echo))

    def _brief(self) -> None:
        """Every station says what it sees. The player's own does too, or nobody would know where we are."""
        for mate in (self._helm, self._sonar):
            self._say(mate.station, mate.report(self._screen(mate.station)))
        self._way()
        engine = self._screen(Station.ENGINE)
        mine = self.mine is Station.ENGINE
        self._say(Station.ENGINE, self._engine.call(engine) if mine else self._engine.advise(engine))

    def _way(self) -> None:
        if self.mine is not Station.CHART:
            self._say(Station.CHART, self._chart.advise(self._screen(Station.CHART)))
        else:  # the player calls the way when they press Go
            self._helm.course = ()
        self._steer()

    def _steer(self) -> None:
        if self.mine is Station.HELM:
            return
        screen = self._screen(Station.HELM)
        course = () if self._stay else self._helm.course[: screen["steps"]]
        if course and course[0] in screen["rock"]:
            self._say(Station.HELM, f"I cannot go {course[0]}. There is rock.")
            course = ()
        self.room.plan(self._keys[Station.HELM], "helm", list(course))
