"""What the session enforces and the verifier checks again."""

from __future__ import annotations

from wickerwood.env import Wickerwood

SEED = 3006
# Far more than any run needs: night falls in every fight, so a run always ends by itself.
MAX_PICKS = 1500


def new_game() -> Wickerwood:
    game = Wickerwood()
    game.reset(SEED)
    return game
