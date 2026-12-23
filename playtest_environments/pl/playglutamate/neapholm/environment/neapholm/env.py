"""Neapholm as a `GameEnvironment`: one order at a time, and everything about the island in the open."""

from __future__ import annotations

from interfaces import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

from .engine import (
    GOAL,
    HEXES,
    NAMES,
    Built,
    Ground,
    Island,
    Job,
    Night,
    OrderError,
    Tile,
    make_island,
    name_of,
    order,
)

ENVIRONMENT_ID = "playglutamate/neapholm"
ENVIRONMENT_VERSION = "1.0.0"
COUNTS = ("night", "hands", "idle", "food", "timber", "stone", "stages", "ships")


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
        flooded=tuple(NAMES[name] for name in state["flooded"]),
        news=tuple(state["news"]),
    )


class Neapholm(GameEnvironment):
    """Actions are jobs. All but `comb` and `sleep` need `args={"tile": "E5"}`."""

    def __init__(self, seed: int = 0) -> None:
        self.island = make_island(seed)

    def reset(self, seed: int = 0) -> JsonObject:
        self.island = make_island(seed)
        return self.state()

    def step(self, action: Action) -> StepResult:
        try:
            job = Job(action.name)
            tile = action.args.get("tile")
            at = NAMES.get(tile.upper()) if isinstance(tile, str) else None
            if tile is not None and (at is None or job in (Job.COMB, Job.SLEEP)):
                raise OrderError(f"{job} takes no tile." if at else "There is no such tile.")
            order(self.island, job, at)
        except OrderError as error:
            return StepResult(self.state(), self.status(), changed=False, message=str(error))
        except ValueError:
            message = f"There is no job called {action.name!r}."
            return StepResult(self.state(), self.status(), changed=False, message=message)
        message = " ".join(self.island.news) if job is Job.SLEEP else ""
        return StepResult(self.state(), self.status(), changed=True, message=message)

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
