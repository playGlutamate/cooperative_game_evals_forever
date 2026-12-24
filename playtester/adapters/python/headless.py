"""Plays a `GameEnvironment`, the interface of the games in the repository that playtester comes from.

Nobody writes an adapter for one. It is known by its base class, which is never imported, so playtester needs
nothing of that repository. Such a game keeps a promise that few others make: the same seed and the same
actions always give the same states. That is why it can be played again and compared, which is the ability
`replay`.

A player sees the picture, the messages of the game, and what `describe()`, `observe(player)` or `view()`
says, if the game has one of them. The state is only for the maker, because it also holds what is hidden.
"""

from __future__ import annotations

import inspect
import io
import json
import sys
from collections.abc import Mapping
from typing import Any

from playtester.adapters.python.playtester_adapter import Refused

BASE = "GameEnvironment"
WORDS = ("describe", "observe", "view")
LARGEST_SIDE = 1280
ANYTHING = {"type": "object", "properties": {}, "additionalProperties": True}


def _base(thing: Any) -> type | None:
    found = (kind for kind in type(thing).__mro__[1:] if kind.__name__ == BASE)
    return next((kind for kind in found if hasattr(kind, "step") and hasattr(kind, "action_names")), None)


def is_game_environment(thing: Any) -> bool:
    return _base(thing) is not None


class HeadlessGame:
    """What the engine asks of a Python game, answered by a `GameEnvironment`."""

    engine = "python"
    replay = True

    def __init__(self, environment: Any) -> None:
        base = _base(environment)
        assert base is not None
        self._game = environment
        self._action = sys.modules[base.__module__].Action
        self.name = type(environment).__name__.removesuffix("Env")
        self.about = inspect.cleandoc(type(environment).__doc__ or "")
        players = getattr(environment, "players", ())
        names = range(players) if isinstance(players, int) else players
        self.players = tuple(map(str, names)) if len(names) > 1 else ()
        self._message = ""
        self._words = next((name for name in WORDS if callable(getattr(environment, name, None))), "")
        if type(environment).render_png is not getattr(base, "render_png", None):
            self.screenshot = self._picture

    @property
    def actions(self) -> list[dict[str, Any]]:
        return [{"name": name, "arguments": ANYTHING} for name in self._game.action_names()]

    def reset(self, seed: int = 0) -> None:
        self._message = ""
        self._game.reset(seed=seed)

    def act(self, name: str, arguments: Mapping[str, Any], player: str | None = None) -> None:
        number = self.players.index(player) if player is not None else 0
        result = self._game.step(self._action(name, number, dict(arguments)))
        if not result.changed:
            raise Refused(result.message or "Nothing changed.")
        self._message = result.message

    def state(self) -> dict[str, Any]:
        state: dict[str, Any] = self._game.state()
        return state

    def observe(self, player: str | None = None) -> dict[str, Any]:
        message, self._message = self._message, ""
        return {
            "text": self._text(player),
            "status": str(self._game.status().value),
            "events": [message] if message else [],
        }

    def _text(self, player: str | None) -> str:
        if not self._words:
            return ""
        speak = getattr(self._game, self._words)
        number = self.players.index(player) if player is not None else 0
        said = speak(number) if inspect.signature(speak).parameters else speak()
        return said if isinstance(said, str) else json.dumps(said, ensure_ascii=False)

    def _picture(self, player: str | None = None) -> bytes:
        png: bytes = self._game.render_png()
        from PIL import Image

        with Image.open(io.BytesIO(png)) as picture:
            if max(picture.size) <= LARGEST_SIDE:
                return png
            picture.thumbnail((LARGEST_SIDE, LARGEST_SIDE))
            file = io.BytesIO()
            picture.save(file, "PNG")
        return file.getvalue()
