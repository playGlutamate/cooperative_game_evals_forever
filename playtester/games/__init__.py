"""The ways to reach a game. Each is one file here, with `def open_game(settings: Settings) -> Game`.

`[game] kind` in playtester.toml names the file: adapter (agent 2), python (agent 2), web (agent 2), screen
(agent 7). A new way is a new file, and no other file changes.
"""

from __future__ import annotations

from playtester import plugins
from playtester.errors import PlaytesterError
from playtester.game import Game
from playtester.settings import Settings


def open_game(settings: Settings) -> Game:
    """Starts the game that the settings describe. Close it when you are done."""
    kind = settings.game.get("kind", "adapter")
    known = plugins.names(__name__)
    if kind not in known:
        raise PlaytesterError(f'[game] kind = "{kind}" is unknown', f"use one of: {', '.join(known)}")
    game: Game = plugins.load(__name__, kind).open_game(settings)
    return game
