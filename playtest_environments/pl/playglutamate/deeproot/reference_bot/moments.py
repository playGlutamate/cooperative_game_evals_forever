"""What the page of a training shows of the lives that the bot learns from: their ways, and every first time.

Nothing here draws a random number of the training, so a seed gives the same bots with or without it.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from deeproot.__main__ import write_film
from deeproot.blocks import MILESTONES
from deeproot.engine import Game
from deeproot.film import Recorder

EVERY, PLACES = 25, 48  # steps between two places of a way, and how many places are kept at most
AFTER = 60  # steps that a film goes on after the first time. That of the bloom ends with the game

type Line = dict[str, Any]
type Watch = Callable[[Game], bool]  # sees the game after every step. True ends it


class Way:
    """Where one life went, and what ended it."""

    def __init__(self, game: Game) -> None:
        self.game, self.every = game, EVERY
        self.path = [self.here()]

    def here(self) -> list[int]:
        me = self.game.players[0]
        return [int(me.x), int(me.y), int(me.z)]

    def step(self) -> None:
        if self.game.step_count % self.every == 0:
            self.path.append(self.here())
            if len(self.path) > PLACES:
                self.path, self.every = self.path[::2], 2 * self.every

    def told(self) -> Line:
        game = self.game
        by = next((event["by"] for event in game.events if event["kind"] == "death"), None)
        ended = {"end": self.here(), "steps": game.step_count, "by": by}
        ended["had"] = [MILESTONES.index(name) for name in game.milestones]
        return {"seed": game.seed, "every": self.every, "path": self.path} | ended


def scene(job: tuple[Callable[..., Any], tuple[Any, ...], str, Path]) -> Line | None:
    """Lives a life once more, up to a little after its first `name`, and writes its film."""
    live, arguments, name, path = job
    recorders: list[Recorder] = []
    reached: list[int] = []
    game: Game | None = None

    def watch(now: Game) -> bool:
        nonlocal game
        game = now
        if not recorders:
            recorders.append(Recorder(now))
            return False
        recorders[0].frame()
        if not reached and name in now.milestones:
            reached.append(now.step_count)
        return bool(reached) and name != "bloom" and now.step_count >= reached[0] + AFTER

    live(arguments, watch)
    if game is None or not reached:
        return None
    write_film(recorders[0], path)
    return {"seed": game.seed, "step": reached[0], "film": {"file": f"{path.parent.name}/{path.name}"}}


class Firsts:
    """Tells of each milestone once in a training: in which life it was first reached, with a film of it."""

    def __init__(self, trainer: Any) -> None:
        self.trainer = trainer
        self.seen = {line["name"] for line in trainer.t.lines if line["kind"] == "first"}
        self.filming: list[tuple[Line, Any]] = []

    def look(
        self, live: Callable[..., Any], job: tuple[Any, ...], game: Line, number: int, member: int | None
    ) -> None:
        """`live(job)` is what gave `game`. A helper lives it again if something in it was a first time.

        `member` is None for the bot of the round, when it plays the check worlds.
        """
        for name in game["milestones"]:
            if name not in self.seen:
                self.seen.add(name)
                path = self.trainer.t.folder / "films" / f"first_{name}.json"
                line = {"kind": "first", "name": name, "round": number, "member": member}
                line["seconds"] = self.trainer.spent()
                film = self.trainer.pool.apply_async(scene, ((live, job, name, path),))
                self.filming.append((line, film))

    def tell(self) -> None:
        """Waits for the films and writes their lines, in the order in which the lives were looked at.

        Call it at a fixed place of a round, and before the `round` line: then a training that was stopped
        and goes on writes the same lines as an unbroken one.
        """
        while self.filming:
            line, film = self.filming.pop(0)
            if more := film.get(timeout=24 * 3600):
                self.trainer.t.add(line | more)
