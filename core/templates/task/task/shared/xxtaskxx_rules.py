"""What the session enforces and the verifier checks again."""

from __future__ import annotations

from xxmodulexx import XxClassxX

from interfaces import GameEnvironment
from interfaces.serialization import JsonObject

ENVIRONMENT_ID = "xxownerxx/xxgamexx"
ENVIRONMENT_VERSION = "xxversionxx"
SEED = 0
MAX_ACTIONS = 100


def new_game() -> GameEnvironment:
    game = XxClassxX()
    game.reset(SEED)
    return game


def progress(state: JsonObject) -> float:
    """How far along a state is, from 0 to 1. It is the partial credit of an attempt that does not win."""
    return xxprogressxx
