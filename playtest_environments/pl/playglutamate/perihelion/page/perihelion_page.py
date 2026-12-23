"""The page that people play on: the game's own small server, a level each day, and levels by players.

It lies outside `environment/`, because tasks copy the game's code into their containers from there. The
server keeps nothing about those levels. The page remembers its launches in the browser.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from datetime import date
from http import HTTPStatus
from math import hypot, radians
from urllib.parse import parse_qs, urlsplit

import shared_levels
from daily import day, fly_day
from perihelion.env import clean_aim
from perihelion.physics import Flight, Level, fly
from perihelion.server import DEFAULT_PORT, HOST, GameServer, Handler

from interfaces.serialization import JsonObject

# One win for each way round that a level of the game has.
WINS = {1: ((326.5, 6.0), (144.0, 6.0)), 2: ((58.5, 19.0),), 3: ((307.9, 36.2),)}


def _reach(power: float) -> float:
    """How far a thumb drags for this power. The same rule as `dragPower` in game.js."""
    return 20 + 600 * (power / 100) ** (1 / 1.6)


def hint(angle: float, power: float, wins: Sequence[tuple[float, float]]) -> str:
    """The one change that brings this aim closest to the nearest win. A direction, never a number."""

    def apart(win: tuple[float, float]) -> tuple[float, float]:
        turn = (win[0] - angle + 180) % 360 - 180
        return radians(turn) * _reach(win[1]), _reach(win[1]) - _reach(power)

    turn, push = min((apart(win) for win in wins), key=lambda both: hypot(*both))
    way = ("anticlockwise" if turn > 0 else "clockwise") if abs(turn) > abs(push) else ""
    way = way or ("harder" if push > 0 else "more gently")
    if hypot(turn, push) < 25:
        return f"Hint: very close! Just a hair {way}."
    return f"Hint: turn your aim {way}." if "clockwise" in way else f"Hint: throw {way}."


def hint_json(data: JsonObject) -> JsonObject:
    angle, power = clean_aim(data.get("angle"), data.get("power"))
    if "date" in data:
        return {"hint": hint(angle, power, [day(read_date(data["date"])).win])}
    if "id" in data or "text" in data:
        shared = shared_levels.asked_for(data)
        # A draft that its author has not won yet has no hints.
        return {"hint": hint(angle, power, [shared.win]) if shared.win and shared.proven else ""}
    level = data.get("level")
    if type(level) is not int or level not in WINS:
        raise ValueError("expected a date, an id, a text, or a level from 1 to 3")
    return {"hint": hint(angle, power, WINS[level])}


def read_date(text: object) -> date:
    if not isinstance(text, str):
        raise ValueError("expected a date such as 2027-01-31")
    return date.fromisoformat(text)


def level_json(level: Level) -> JsonObject:
    bodies: list[JsonObject] = []
    for body in level.bodies:
        place: JsonObject = {"x": body.x, "y": body.y}
        if o := body.orbit:
            place = {"orbit": {"x": o.x, "y": o.y, "radius": o.radius, "phase": o.phase, "period": o.period}}
        bodies.append({**place, "radius": body.radius, "mass": body.mass, "look": body.look})
    rings = [[r.x, r.y, r.radius] for r in level.rings]
    return {"title": level.title, "count": 1, "start": list(level.start), "bodies": bodies, "rings": rings}


def day_json(when: date) -> JsonObject:
    today = day(when)
    angle, power = today.first
    return {
        "date": when.isoformat(),
        "number": today.number,
        "level": level_json(today.level),
        "first": {"angle": angle, "power": power},
    }


def flight_json(flight: Flight, angle: float, power: float) -> JsonObject:
    return {
        "angle": angle,
        "power": power,
        "path": [[round(x, 1), round(y, 1)] for x, y in flight.path],
        "rings": [list(pair) for pair in flight.rings],
        "end": flight.end.value,
    }


def shared_json(shared: shared_levels.Shared) -> JsonObject:
    angle, power = shared.first or (0.0, 50.0)
    return {
        "by": shared.by,
        "proven": shared.proven,
        "level": level_json(shared.level),
        "first": {"angle": angle, "power": power},
    }


def shelf_json() -> JsonObject:
    """What the page needs to show each level by a player. A draft that is no level yet says what is wrong."""
    shown: list[JsonObject] = []
    for name, file in shared_levels.shelf().items():
        try:
            shared = shared_levels.open_level(file)
        except (ValueError, OSError) as error:
            shown.append({"id": name, "file": file.name, "error": str(error)})
            continue
        shown.append({"id": name, **shared_json(shared)})
    for stray in shared_levels.strays():
        shown.append({"id": stray.name, "file": stray.name, "error": shared_levels.belongs(stray)})
    return {"levels": shown}


class PageHandler(Handler):
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        answers = {
            "/api/daily": lambda: day_json(read_date(parse_qs(url.query).get("date", [""])[0])),
            "/api/levels": shelf_json,
        }
        if url.path not in answers:
            super().do_GET()
        elif self._is_local():
            self._answer(answers[url.path])

    def do_POST(self) -> None:
        answers = {
            "/api/daily": self._fly_day,
            "/api/levels": self._fly_shared,
            "/api/made": lambda: shared_json(shared_levels.asked_for(self._read_json())),
            "/api/hint": lambda: hint_json(self._read_json()),
        }
        answer = answers.get(urlsplit(self.path).path)
        if answer is None:
            super().do_POST()
            return
        self.close_connection = True
        if self._is_local():
            self._answer(answer)

    def _fly_day(self) -> JsonObject:
        data = self._read_json()
        when, aim = read_date(data.get("date")), clean_aim(data.get("angle"), data.get("power"))
        return flight_json(fly_day(when, *aim), *aim)

    def _fly_shared(self) -> JsonObject:
        data = self._read_json()
        shared, aim = shared_levels.asked_for(data), clean_aim(data.get("angle"), data.get("power"))
        return flight_json(fly(shared.level, *aim), *aim)

    def _answer(self, make: Callable[[], JsonObject]) -> None:
        try:
            answer = make()
        except ValueError as error:
            self._send_error(HTTPStatus.BAD_REQUEST, str(error))
        else:
            self._send_json(answer)


class PageServer(GameServer):
    def __init__(self, port: int = DEFAULT_PORT, first_level: int = 1) -> None:
        super().__init__(port, first_level)
        self.RequestHandlerClass = PageHandler

    def view(self) -> JsonObject:
        """`daily` tells the page that this server has more levels. The plain game's server has only three."""
        return {**super().view(), "daily": True}


def serve(port: int = DEFAULT_PORT, first_level: int = 1) -> None:
    try:
        server = PageServer(port, first_level)
    except OSError as error:
        sys.exit(f"cannot use port {port}: {error.strerror}. Try another with --port.")
    with server:
        print(f"Perihelion is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
