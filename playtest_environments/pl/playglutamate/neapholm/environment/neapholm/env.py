"""Neapholm as a `GameEnvironment`: one order at a time, and everything about the island in the open."""

from __future__ import annotations

from interfaces import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

from .engine import (
    GOAL,
    HEXES,
    NAMES,
    Built,
    Craft,
    Ground,
    Island,
    Job,
    Night,
    OrderError,
    Tile,
    learn,
    make_island,
    name_of,
    order,
)

ENVIRONMENT_ID = "playglutamate/neapholm"
ENVIRONMENT_VERSION = "1.2.0"
COUNTS = ("night", "hands", "idle", "food", "timber", "stone", "stages", "ships", "met")
CRAFTS = ("masters", "offer", "known")


def status_of(island: Island) -> Status:
    if not island.over:
        return Status.PLAYING
    return Status.WON if island.hands >= GOAL else Status.LOST


def to_json(island: Island) -> JsonObject:
    tiles = {name_of(at): [t.height, t.ground.value, t.built.value, t.salt] for at, t in island.tiles.items()}
    return {
        "tiles": tiles,
        "nights": [[n.tide, n.gale] for n in island.nights],
        **{key: getattr(island, key) for key in COUNTS},
        **{key: [craft.value for craft in getattr(island, key)] for key in CRAFTS},
        "beacon": island.beacon,
        "flooded": [name_of(at) for at in island.flooded],
        "news": list(island.news),
        "status": status_of(island).value,
    }


def from_json(state: JsonObject) -> Island:
    saved = {NAMES[name]: tile for name, tile in state["tiles"].items()}
    return Island(
        # The order of tiles must not depend on how the state was stored.
        tiles={at: Tile(h, Ground(g), Built(b), salt) for at in HEXES for h, g, b, salt in [saved[at]]},
        nights=tuple(Night(tide, gale) for tide, gale in state["nights"]),
        **{key: int(state[key]) for key in COUNTS},
        **{key: tuple(Craft(name) for name in state[key]) for key in CRAFTS},
        beacon=bool(state["beacon"]),
        flooded=tuple(NAMES[name] for name in state["flooded"]),
        news=tuple(state["news"]),
    )


def read_order(text: object) -> Action | None:
    """`field D5`, `comb`, `learn farmer`, `sleep`. None if it cannot be read."""
    words = text.split() if isinstance(text, str) else []
    if len(words) == 1:
        return Action(words[0].lower())
    if len(words) != 2:
        return None
    if words[0].lower() == Job.LEARN:
        return Action(Job.LEARN.value, args={"craft": words[1].lower()})
    return Action(words[0].lower(), args={"tile": words[1].upper()})


class Neapholm(GameEnvironment):
    """Actions are jobs. All but `comb`, `learn` and `sleep` need `args={"tile": "E5"}`.

    `learn` needs `args={"craft": "farmer"}`.
    """

    def __init__(self, seed: int = 0) -> None:
        self.island = make_island(seed)

    def reset(self, seed: int = 0) -> JsonObject:
        self.island = make_island(seed)
        return self.state()

    def step(self, action: Action) -> StepResult:
        try:
            job = Job(action.name)
            self._carry_out(job, action.args)
        except OrderError as error:
            return StepResult(self.state(), self.status(), changed=False, message=str(error))
        except ValueError:
            message = f"There is no job called {action.name!r}."
            return StepResult(self.state(), self.status(), changed=False, message=message)
        message = " ".join(self.island.news) if job is Job.SLEEP else ""
        return StepResult(self.state(), self.status(), changed=True, message=message)

    def _carry_out(self, job: Job, args: JsonObject) -> None:
        tile, craft = args.get("tile"), args.get("craft")
        if job is Job.LEARN:
            if tile is not None or craft not in list(Craft):
                raise OrderError(f"{job} needs a craft: {', '.join(Craft)}.")
            learn(self.island, Craft(craft))
            return
        at = NAMES.get(tile.upper()) if isinstance(tile, str) else None
        if craft is not None or (tile is not None and job in (Job.COMB, Job.BEACON, Job.SLEEP)):
            raise OrderError(f"{job} takes nothing like that.")
        if tile is not None and at is None:
            raise OrderError("There is no such tile.")
        order(self.island, job, at)

    def state(self) -> JsonObject:
        return to_json(self.island)

    def load_state(self, state: JsonObject) -> None:
        self.island = from_json(state)

    def status(self) -> Status:
        return status_of(self.island)

    def action_names(self) -> tuple[str, ...]:
        return tuple(job.value for job in Job)

    def render_png(self) -> bytes:
        # Pillow is only needed for pictures, so graders can do without it.
        from .picture import draw_png

        return draw_png(self.island)
