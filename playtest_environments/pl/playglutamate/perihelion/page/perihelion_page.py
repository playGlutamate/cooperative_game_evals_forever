"""The page that people play on: the game's own small server, and one more level each day.

It lies outside `environment/`, because tasks copy the game's code into their containers from there. The
server keeps nothing about the daily level. The page remembers its launches in the browser.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from datetime import date
from http import HTTPStatus
from math import hypot, radians
from urllib.parse import parse_qs, urlsplit

from daily import day, fly_day
from perihelion.env import clean_aim
from perihelion.physics import Level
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
    level = data.get("level")
    if type(level) is not int or level not in WINS:
        raise ValueError("expected a date, or a level from 1 to 3")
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


def flight_json(when: date, angle: object, power: object) -> JsonObject:
    angle, power = clean_aim(angle, power)
    result = fly_day(when, angle, power)
    return {
        "angle": angle,
        "power": power,
        "path": [[round(x, 1), round(y, 1)] for x, y in result.path],
        "rings": [list(pair) for pair in result.rings],
        "end": result.end.value,
    }


class PageHandler(Handler):
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path != "/api/daily":
            super().do_GET()
        elif self._is_local():
            self._answer(lambda: day_json(read_date(parse_qs(url.query).get("date", [""])[0])))

    def do_POST(self) -> None:
        answers = {"/api/daily": self._fly, "/api/hint": lambda: hint_json(self._read_json())}
        answer = answers.get(urlsplit(self.path).path)
        if answer is None:
            super().do_POST()
            return
        self.close_connection = True
        if self._is_local():
            self._answer(answer)

    def _fly(self) -> JsonObject:
        data = self._read_json()
        return flight_json(read_date(data.get("date")), data.get("angle"), data.get("power"))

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
        """`daily` tells the page that this server has daily levels. The plain game's server has none."""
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
