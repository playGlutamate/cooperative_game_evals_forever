"""A local web server for one game. Python owns the rules and the art; the page draws and sends orders."""

from __future__ import annotations

import json
import re
import sys
from dataclasses import replace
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
    Hex,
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
# With more holes than this there is no ring yet, and where to build one is for the player to find out.
FEW_HOLES = 3
# The news tells what happened. Before the night, the same words tell what will happen.
WILL = (
    (r"The sea took", "The sea will take"),
    (r"(\d+) left hungry", r"\1 will leave hungry"),
    (r"(\d+) left without a bed", r"\1 will leave for want of a bed"),
)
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


def _tonight(island: Island, idle: int | None = None) -> Island:
    """The island tomorrow morning, if everybody goes to sleep now, or if so many of them are idle."""
    after = island.copy()
    after.idle = island.idle if idle is None else idle
    order(after, Job.SLEEP)
    return after


def _forecast(after: Island, *words: str) -> list[str]:
    """The news with one of these words in it, told before it happens."""
    lines = [line for line in after.news if any(word in line for word in words)]
    for past, future in WILL:
        lines = [re.sub(past, future, line) for line in lines]
    return lines


def _hungry(after: Island) -> int:
    return next((int(line.split()[0]) for line in after.news if line.endswith("left hungry.")), 0)


def loss(island: Island) -> str:
    """The people and houses that this night would take. The page asks once before it lets that happen."""
    if island.over:
        return ""
    after = _tonight(island)
    homes = [line for line in _forecast(after, "The sea took") if "house at" in line or "hall at" in line]
    return " ".join([*homes, *_forecast(after, "left")])


def _why_hungry(before: Island, after: Island) -> str:
    """The reason for the morning's hunger, if it was that nobody had time for the fields."""
    untended = after.fields - min(before.idle, after.fields)
    if not _hungry(after) or not untended:
        return ""
    all_of_them = "the field" if untended == 1 else "the fields"
    which = all_of_them if untended == after.fields else f"{untended} of the {after.fields} fields"
    return f" Nobody was idle to tend {which}."


def ahead(island: Island) -> str:
    """What the coming night does if everybody goes to sleep now, and what keeps new people away."""
    if island.over:
        return ""
    after = _tonight(island)
    lost = _forecast(after, "The sea took")
    if island.tended < island.fields:
        wasted = island.fields - island.tended
        food = wasted * island.field_food
        which = "The field" if island.fields == 1 else f"{wasted} of {island.fields} fields"
        lost.append(f"{which} will not be tended, which costs {food} food.")
    if after.hands < island.hands:
        return " ".join([*lost, *_forecast(after, " left ")])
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
    hunger = [_hungry(_tonight(island, idle)) for idle in range(island.idle + 1)]
    if fewest := min(hunger):
        return _too_little_food(island, fewest)
    needed = hunger.index(0)
    plan = _plan(island)
    if needed and (needed == island.idle or plan.startswith("sleep now")):
        them = "the last one who is idle" if island.idle == 1 else f"the {island.idle} who are idle"
        return f"sleep now. Leave {them} to the fields, or {hunger[0]} will leave hungry tonight."
    if needed:
        first = f"leave {needed} idle for the fields, or {hunger[0]} will leave hungry tonight."
        return f"{first} With the others: {plan}"
    return plan


def _too_little_food(island: Island, hungry: int) -> str:
    """What to do if some leave hungry tonight, even with everybody who is still idle in the fields."""
    trial = island.copy()
    trial.timber = max(island.timber, FIELD_TIMBER)
    here = next((at for at in HEXES if not refuse(trial, Job.FIELD, at)), None)
    if here is not None:
        order(trial, Job.FIELD, here)
        if _hungry(_tonight(trial)) < hungry:
            cost = f"A field costs {FIELD_TIMBER} timber and needs somebody idle to tend it."
            return f"more food today, or {hungry} will leave hungry tonight. {cost}"
    if island.fields > island.idle:
        return f"{hungry} will leave hungry tonight, for want of idle people in the fields. Undo a job."
    return f"{hungry} will leave hungry tonight, whatever you do now. For the others: {_plan(island)}"


def _plan(island: Island) -> str:
    income = min(island.fields, island.hands) * island.field_food
    breakfast = island.food + island.tended * island.field_food
    if 0 < island.idle <= island.fields and breakfast < 2 * island.hands:
        return "sleep now. Whoever is still idle tends the fields, and the food is needed."
    danger, at_risk = _first_danger(island)
    # A field is cheap to sow again, so a wall for it may not be worth the work.
    if holes := _holes(island, danger) if at_risk else []:
        *others, last = map(name_of, holes)
        way = f"The water comes in at {', '.join(others)}{' and ' if others else ''}{last}."
    elif at_risk.startswith("the field") and " more" not in at_risk:
        way = "Raise dykes around it, or let it go."
    else:
        way = "A ring of dykes does it."
    warning = f"keep the tide of night {danger} away from {at_risk}. {way}"
    ahead_of_time = at_risk and danger - island.night <= IN_TIME
    house, field = f"A house costs {HOUSE_TIMBER} timber.", f"A field costs {FIELD_TIMBER} timber."
    dark = island.stages < STAGES_PER_SHIP
    ship_is_near = 0 < GREAT_NIGHT - island.night <= IN_TIME + 1 and not island.beacon
    # A stage of the lighthouse is soon built again. The great ship comes once.
    can_wait = ship_is_near and not dark and at_risk.startswith("the lighthouse")
    if at_risk and danger - island.night <= SOON and not can_wait:
        return warning
    if island.food + (1 if dark else FOOD_DAYS) * (income - island.hands) < 0:
        return f"more food, before people leave. {field}"
    if dark:
        missing = STAGES_PER_SHIP - island.stages
        how_many = "One more stage" if missing == 1 else f"{missing} more stages, each"
        each = f"{STAGE_TIMBER} timber and {STAGE_STONE} stone"
        return f"light the old lighthouse. {how_many} for {each}, and ships come."
    if ship_is_near:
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
    if income < island.hands and island.food + 2 * FOOD_DAYS * (income - island.hands) < 0:
        return f"another field. All of them together feed {income} of the {island.hands} people. {field}"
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


def _holes(island: Island, danger: int) -> list[Hex]:
    """The tiles to raise, lowest first, if a ring of dykes is there but for a few tiles."""
    tide = island.nights[danger - 1].tide
    wet = flood(island.tiles, tide)
    threatened = {at for at in wet if island.tiles[at].built not in (Built.NOTHING, Built.DYKE)}
    ready = island.copy()
    ready.idle = max(1, island.idle)
    open_tiles = [at for at in HEXES if at in wet and not refuse(ready, Job.DYKE, at)]
    # Raise them all, then take away what is not needed. What stands already is the last to go.
    open_tiles.sort(key=lambda at: (island.tiles[at].built is Built.DYKE, island.tiles[at].height))
    raised = {at: replace(island.tiles[at], height=tide) for at in open_tiles}
    needed = set(open_tiles)

    def dry() -> bool:
        return not threatened & flood({**island.tiles, **{at: raised[at] for at in needed}}, tide)

    if not dry():
        return []
    for at in open_tiles:
        needed.discard(at)
        if not dry():
            needed.add(at)
    if len(needed) > FEW_HOLES:
        return []
    return sorted(needed, key=lambda at: (island.tiles[at].height, HEXES.index(at)))


def _first_danger(island: Island) -> tuple[int, str]:
    """The first night whose tide would reach a building as things stand, and what it would reach."""
    for number in range(island.night, len(island.nights)):
        wet = flood(island.tiles, island.nights[number].tide)
        built = [(island.tiles[at].built, at) for at in HEXES if at in wet]
        # A lost stage is the smallest loss, so it is named last.
        built.sort(key=lambda found: found[0] is Built.TOWER)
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
        "loss": loss(island),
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
        before, evening = self.game.state(), self.game.island.copy()
        sleeping = name == Job.SLEEP and not self.game.island.over
        frames = nightfall(self.game.island) if sleeping else []
        result = self.game.step(Action(name, args=args))
        if result.changed:
            self.past.append(before)
        message = result.message
        if sleeping:
            frames += daybreak(self.game.island)
            message += _why_hungry(evening, self.game.island)
        return {"changed": result.changed, "message": message, "frames": frames, "view": self.view()}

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
