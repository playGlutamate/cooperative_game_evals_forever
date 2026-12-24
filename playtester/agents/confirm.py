"""Does it happen again? Repeats the exact actions that led to a crash, without a model and without cost.

A model can be wrong about a bug. The same actions that crash the game a second time are a fact, and the
shortest list of them that still does is the best present for whoever has to fix it.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from playtester.agents.interface import GameLike, JsonObject
from playtester.agents.session import Failure, failure_kind

MOST_TRIES = 40
MOST_SECONDS = 90.0
MOST_FAILURES = 3  # that are looked at, over all players


@dataclass(slots=True)
class Confirmed:
    tries: int = 0  # with the whole list of actions
    happened: int = 0
    steps: list[JsonObject] = field(default_factory=list)  # the shortest list that we found
    shortened: bool = False


@dataclass(slots=True)
class Confirmer:
    open_game: Callable[[], GameLike]
    seed: int | None
    most_seconds: float = MOST_SECONDS
    tries: int = 0
    _until: float = 0.0

    def check(self, failure: Failure) -> Confirmed:
        """Twice with all the actions, then with fewer and fewer."""
        self._until = time.monotonic() + self.most_seconds
        self.tries = 0
        result = Confirmed(steps=failure.steps)
        for _ in range(2):
            if self._spent():
                break
            result.tries += 1
            result.happened += self._fails(failure.steps, failure.kind)
        # Only what happens every time can be made shorter. Otherwise luck would look like a cause.
        if result.happened == result.tries and result.happened and failure.kind == "crash":
            shorter = self._shorten(failure.steps, failure.kind)
            result.shortened = len(shorter) < len(failure.steps)
            result.steps = shorter
        return result

    def _spent(self) -> bool:
        return self.tries >= MOST_TRIES or time.monotonic() > self._until

    def _shorten(self, steps: list[JsonObject], kind: str) -> list[JsonObject]:
        """Leaves out ever smaller parts, and keeps what is still enough for the crash."""
        size = len(steps) // 2
        while size >= 1:
            start = 0
            while start < len(steps):
                if self._spent():
                    return steps
                fewer = steps[:start] + steps[start + size :]
                if fewer and self._fails(fewer, kind):
                    steps = fewer
                else:
                    start += size
            size //= 2
        return steps

    def _fails(self, steps: list[JsonObject], kind: str) -> bool:
        self.tries += 1
        game = None
        try:
            game = self.open_game()
            game.reset(self.seed if "seed" in game.info.can else None)
            for number, step in enumerate(steps, 1):
                try:
                    game.act(step["name"], step["arguments"])
                except Exception as error:
                    found = failure_kind(error)
                    if found is None:
                        raise
                    # A crash before the last action is another crash.
                    return found == kind and number == len(steps)
        except Exception as error:
            if failure_kind(error) is None:
                raise
        finally:
            if game is not None:
                game.close()
        return False
