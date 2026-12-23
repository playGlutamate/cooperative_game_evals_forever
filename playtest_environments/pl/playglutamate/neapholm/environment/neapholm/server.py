"""A local web server for one game. Python owns the rules and the art; the page draws and sends orders."""

from __future__ import annotations

import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from interfaces import Action
from interfaces.serialization import JsonObject

from .engine import (
    BEACON_TIMBER,
    FIELD_TIMBER,
    FLOOR_TIMBER,
    GOAL,
    GREAT_FOOD,
    GREAT_NIGHT,
    GREAT_PEOPLE,
    HEXES,
    HOUSE_TIMBER,
    MASTER_NIGHTS,
    STAGE_STONE,
    STAGE_TIMBER,
    STAGES_PER_SHIP,
    Built,
    Craft,
    Ground,
    Island,
    Job,
    flood,
    name_of,
    order,
    refuse,
)
from .env import Neapholm
from .picture import night_sea
from .scene import DAY_SEA, paint
from .text import CRAFTS

HOST = "127.0.0.1"
DEFAULT_PORT = 8000
MAX_BODY = 4096
MAX_SEED = 2**32
WEB = Path(__file__).resolve().parent.parent / "web"
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
}
REACH = 12
# As many ships as the picture has room for.
FLEET = 4
WITHOUT_TILE = (Job.COMB, Job.LEARN, Job.BEACON, Job.SLEEP)
DARK = 0.82
SOON, IN_TIME, FOOD_DAYS = 3, 6, 5
# What an island is called with so many people, for those who want more than to win.
MARKS = {
    10: "a hamlet",
    15: "a village",
    20: "a small town",
    GOAL: "an island that held",
    32: "an island they will sing about",
}
# Pictures of one night: short enough to see twenty-four of them.
RISING, STANDING, FALLING = 12, 6, 8


def picture_of(island: Island, sea: float = DAY_SEA, dusk: float = 0.0, ships: int = 0) -> JsonObject:
    return dict(paint(island, sea, dusk, ships, REACH).to_json())


def ahead(island: Island) -> str:
    """What the coming night does if everybody goes to sleep now, and what keeps new people away."""
    if island.over:
        return ""
    after = island.copy()
    order(after, Job.SLEEP)
    lost = [line for line in after.news if line.startswith("The sea took")]
    if island.tended < island.fields:
        wasted = island.fields - island.tended
        food = wasted * island.field_food
        lost.append(f"{wasted} of {island.fields} fields will not be tended, which costs {food} food.")
    if after.hands < island.hands:
        return " ".join([*lost, *(line for line in after.news if " left " in line)])
    if after.hands > island.hands:
        return " ".join([*lost, f"{after.hands - island.hands} will come to stay."])
    tower = island.tower()
    if island.stages < STAGES_PER_SHIP:
        reason = f"the lighthouse has {island.stages} of the {STAGES_PER_SHIP} stages a lamp needs"
    elif tower in after.flooded:
        reason = "the lighthouse will stand in water"
    elif island.timber == 0:
        reason = "the lamp has no timber to burn"
    elif after.beds <= island.hands:
        reason = "every bed is taken"
    else:
        reason = "there is no food to spare"
    return " ".join([*lost, f"Nobody new: {reason}."])


def next_goal(island: Island) -> str:
    """One thing worth doing next, for somebody who plays for the first time. It is advice, not a rule."""
    if island.over:
        return ""
    if island.offer:
        last = island.met == len(MASTER_NIGHTS)
        what = "You will do without the other one." if last else "The other craft comes back later."
        return f"choose what the master teaches. {what}"
    income = min(island.fields, island.hands) * island.field_food
    breakfast = island.food + island.tended * island.field_food
    if 0 < island.idle <= island.fields and breakfast < 2 * island.hands:
        return "sleep now. Whoever is still idle tends the fields, and the food is needed."
    danger, at_risk = _first_danger(island)
    # A field is cheap to sow again, so a wall for it may not be worth the work.
    way = (
        "Raise dykes around it, or let it go."
        if at_risk.startswith("the field") and " more" not in at_risk
        else "A ring of dykes does it."
    )
    warning = f"keep the tide of night {danger} away from {at_risk}. {way}"
    ahead_of_time = at_risk and danger - island.night <= IN_TIME
    house, field = f"A house costs {HOUSE_TIMBER} timber.", f"A field costs {FIELD_TIMBER} timber."
    if at_risk and danger - island.night <= SOON:
        return warning
    dark = island.stages < STAGES_PER_SHIP
    if island.food + (1 if dark else FOOD_DAYS) * (income - island.hands) < 0:
        return f"more food, before people leave. {field}"
    if dark:
        missing = STAGES_PER_SHIP - island.stages
        how_many = "One more stage" if missing == 1 else f"{missing} more stages, each"
        each = f"{STAGE_TIMBER} timber and {STAGE_STONE} stone"
        return f"light the old lighthouse. {how_many} for {each}, and ships come."
    if 0 < GREAT_NIGHT - island.night <= IN_TIME + 1 and not island.beacon:
        passing = f"the great ship passes on night {GREAT_NIGHT}"
        brings = f"brings {GREAT_PEOPLE} people, who need beds and food"
        return f"{passing}. A beacon of {BEACON_TIMBER} timber {brings}."
    if island.timber <= 1:
        left = "and this is the last" if island.timber else "and there is none"
        return f"timber for the lamp. It burns 1 a night, {left}. No light, no ships."
    if island.hands >= GOAL:
        if at_risk:
            return warning
        further = next(((mark, name) for mark, name in MARKS.items() if mark > island.hands), None)
        more = f" With {further[0]} it is {further[1]}." if further else ""
        return f"keep all {island.hands} fed and dry until night {len(island.nights)}.{more}"
    if island.beds <= island.hands or income <= island.hands:
        if not _has_safe_grass(island):
            land = "more land. Raise dykes further out, even in the shallows: what they close in falls dry."
            return f"{land} Or put a second floor on a house."
    if island.beds <= island.hands:
        return f"a bed for the next settler. {house}"
    if income <= island.hands:
        return f"food for the next settler. {field}"
    return (
        warning if ahead_of_time else f"room for {GOAL - island.hands} more people: beds, fields and dykes."
    )


def _has_safe_grass(island: Island) -> bool:
    """Is there a tile left to build on that will stay dry for some nights?"""
    highest = max(night.tide for night in island.nights[island.night : island.night + IN_TIME])
    wet = flood(island.tiles, highest)
    return any(
        tile.ground in (Ground.GRASS, Ground.WOOD) and tile.built is Built.NOTHING and at not in wet
        for at, tile in island.tiles.items()
    )


def _first_danger(island: Island) -> tuple[int, str]:
    """The first night whose tide would reach a building as things stand, and what it would reach."""
    for number in range(island.night, len(island.nights)):
        wet = flood(island.tiles, island.nights[number].tide)
        built = [(island.tiles[at].built, at) for at in HEXES if at in wet]
        found = [
            f"the {'lighthouse' if kind is Built.TOWER else kind} at {name_of(at)}"
            for kind, at in built
            if kind not in (Built.NOTHING, Built.DYKE)
        ]
        if found:
            more = f" and {len(found) - 1} more" if len(found) > 1 else ""
            return number + 1, found[0] + more
    return 0, ""


def _ship_question(island: Island) -> bool:
    """Is today the day to decide about the beacon?"""
    return island.night + 1 == GREAT_NIGHT and not refuse(island, Job.BEACON, None)


def _great_ship(island: Island) -> JsonObject:
    """What the page says about the great ship: when, what it brings, and whether it can be called now."""
    return {
        "night": GREAT_NIGHT,
        "people": GREAT_PEOPLE,
        "food": GREAT_FOOD,
        "timber": BEACON_TIMBER,
        "today": island.night + 1 == GREAT_NIGHT and not island.over,
        "refused": refuse(island, Job.BEACON, None),
        "lit": island.beacon,
        "beds_free": island.beds - island.hands,
    }


def rest(island: Island) -> int:
    """Night after night, tend the fields and comb the beach, until something needs a decision."""
    nights = 0
    while not island.over and not island.offer and not _ship_question(island):
        trial = island.copy()
        while trial.idle > trial.fields:
            order(trial, Job.COMB)
        order(trial, Job.SLEEP)
        if trial.hands < island.hands or any(line.startswith("The sea took") for line in trial.news):
            break
        while island.idle > island.fields:
            order(island, Job.COMB)
        order(island, Job.SLEEP)
        nights += 1
        if any(line.startswith("The gale") for line in island.news):
            break
    return nights


def view(game: Neapholm, seed: int, *, can_undo: bool) -> JsonObject:
    """Everything the page shows. Nothing in this game is hidden."""
    island = game.island
    jobs = {
        name_of(at): {job.value: refuse(island, job, at) for job in Job if job not in WITHOUT_TILE}
        for at in HEXES
    }
    covered = [
        [name_of(at) for at in HEXES if at in wet and island.tiles[at].ground is not Ground.SHALLOWS]
        for wet in (flood(island.tiles, night.tide) for night in island.nights)
    ]
    return {
        "state": game.state(),
        "beds": island.beds,
        "goal": GOAL,
        "seed": seed,
        "can_undo": can_undo,
        "jobs": jobs,
        "covered": covered,
        "ahead": ahead(island),
        "food": island.tended * island.field_food,
        "ship": _great_ship(island),
        "floor": {"timber": FLOOR_TIMBER, "beds": island.house_beds},
        # Only for an island that has what it needs. Before that, resting would be bad advice.
        "rest": rest(island.copy()) if island.hands >= GOAL else 0,
        "marks": list(MARKS.items()),
        "next": next_goal(island),
        "crafts": {craft.value: CRAFTS[craft] for craft in Craft},
        "yields": {
            "fell": island.fell_timber,
            "comb": island.comb_timber,
            "field": island.field_food,
            "house": island.house_beds,
            "dyke": island.dyke_rise,
        },
        "scene": picture_of(island),
    }


def nightfall(island: Island) -> list[JsonObject]:
    """Dusk, the tide coming in, and the ships. Call it before the night has been worked out."""
    top = night_sea(island.nights[island.night].tide)
    frames = []
    for i in range(1, RISING + 1):
        share = i / RISING
        ease = share * share * (3 - 2 * share)
        frames.append(picture_of(island, DAY_SEA + (top - DAY_SEA) * ease, DARK * min(1.0, share * 1.6)))
    tower = island.tower()
    dry = tower is not None and tower not in flood(island.tiles, top)
    ships = island.stages // STAGES_PER_SHIP if dry and island.timber else 0
    if island.beacon and island.night + 1 == GREAT_NIGHT:
        ships = FLEET
    return frames + [picture_of(island, top, DARK, ships)] * STANDING


def daybreak(island: Island) -> list[JsonObject]:
    """The water going out over what is left. Call it after the night."""
    top = night_sea(island.nights[island.night - 1].tide)
    return [
        picture_of(island, top + (DAY_SEA - top) * i / FALLING, DARK * (1 - i / FALLING))
        for i in range(1, FALLING)
    ]


class GameServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int = DEFAULT_PORT, seed: int = 0) -> None:
        super().__init__((HOST, port), Handler)
        self.game = Neapholm()
        self.lock = Lock()
        self.seed = seed
        self.past: list[JsonObject] = []
        self.game.reset(seed)
        # Requests are looked up here, never joined onto a path.
        self.files = {f"/{p.name}": p for p in WEB.iterdir() if p.suffix in CONTENT_TYPES}
        self.files["/"] = self.files["/index.html"]
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}

    def view(self) -> JsonObject:
        return view(self.game, self.seed, can_undo=bool(self.past))

    def order(self, data: JsonObject) -> JsonObject:
        name = data.get("name")
        args = {key: data[key] for key in ("tile", "craft") if key in data}
        if not isinstance(name, str) or not all(isinstance(value, str) for value in args.values()):
            raise ValueError('expected {"name": string} with a "tile" or a "craft"')
        before = self.game.state()
        sleeping = name == Job.SLEEP and not self.game.island.over
        frames = nightfall(self.game.island) if sleeping else []
        result = self.game.step(Action(name, args=args))
        if result.changed:
            self.past.append(before)
        if sleeping:
            frames += daybreak(self.game.island)
        return {"changed": result.changed, "message": result.message, "frames": frames, "view": self.view()}

    def rest(self) -> JsonObject:
        """Several quiet nights at once. Undo takes them all back."""
        before = self.game.state()
        nights = rest(self.game.island)
        if nights:
            self.past.append(before)
        news = " ".join(self.game.island.news)
        frames = daybreak(self.game.island) if nights else []
        message = f"{nights} quiet nights. {news}" if nights else "Something needs you first."
        return {"changed": nights > 0, "message": message, "frames": frames, "view": self.view()}

    def undo(self) -> JsonObject:
        if self.past:
            self.game.load_state(self.past.pop())
        return self.view()

    def restart(self, data: JsonObject) -> JsonObject:
        seed = data.get("seed", self.seed)
        if type(seed) is not int or not 0 <= seed < MAX_SEED:
            raise ValueError(f"seed must be a whole number from 0 to {MAX_SEED - 1}")
        self.seed, self.past = seed, []
        self.game.reset(seed)
        return self.view()


class Handler(BaseHTTPRequestHandler):
    server: GameServer
    timeout = 10

    def do_GET(self) -> None:
        if not self._is_local():
            return
        path = urlsplit(self.path).path
        if path == "/api/view":
            with self.server.lock:
                found = self.server.view()
            self._send_json(found)
        elif path == "/api/frame.png":
            with self.server.lock:
                frame = self.server.game.render_png()
            self._send(HTTPStatus.OK, "image/png", frame)
        elif file := self.server.files.get(path):
            self._send(HTTPStatus.OK, CONTENT_TYPES[file.suffix], file.read_bytes())
        else:
            self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        # The body may be left unread on an error, so do not reuse the connection.
        self.close_connection = True
        if not self._is_local():
            return
        try:
            data = self._read_json()
            with self.server.lock:
                match urlsplit(self.path).path:
                    case "/api/order":
                        reply = self.server.order(data)
                    case "/api/undo":
                        reply = self.server.undo()
                    case "/api/rest":
                        reply = self.server.rest()
                    case "/api/reset":
                        reply = self.server.restart(data)
                    case _:
                        self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
                        return
        except (ValueError, RecursionError) as error:
            self._send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            return
        self._send_json(reply)

    def _is_local(self) -> bool:
        """Refuse other sites' pages, including ones whose domain was pointed at this machine."""
        origin = self.headers.get("Origin")
        local_host = self.headers.get("Host") in self.server.hosts
        if local_host and (origin is None or origin in {f"http://{host}" for host in self.server.hosts}):
            return True
        self._send_json({"error": "only this machine's own page may use this server"}, HTTPStatus.FORBIDDEN)
        return False

    def _read_json(self) -> JsonObject:
        length = int(self.headers.get("Content-Length", 0))
        if not 0 < length <= MAX_BODY:
            raise ValueError(f"expected a JSON body of at most {MAX_BODY} bytes")
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    def _send_json(self, data: JsonObject, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(status, "application/json", json.dumps(data, separators=(",", ":")).encode())

    def _send(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet: a line per move is noise."""


def serve(port: int = DEFAULT_PORT, seed: int = 0) -> None:
    try:
        server = GameServer(port, seed)
    except OSError as error:
        sys.exit(f"cannot use port {port}: {error.strerror}. Try another with --port.")
    with server:
        print(f"Neapholm is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
