"""Let any agent playtest a game made in any engine."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    # The same names as in _OFFERED, so that editors and type checkers know them.
    from playtester.adapters.python.playtester_adapter import Refused as Refused
    from playtester.agents.run import run as run
    from playtester.game import Action as Action
    from playtester.game import Game as Game
    from playtester.game import GameCrashed as GameCrashed
    from playtester.game import GameError as GameError
    from playtester.game import GameHung as GameHung
    from playtester.game import GameInfo as GameInfo
    from playtester.game import GameNotStarted as GameNotStarted
    from playtester.game import Observation as Observation
    from playtester.game import ProtocolError as ProtocolError
    from playtester.game import Status as Status
    from playtester.game import UnknownAction as UnknownAction
    from playtester.games import open_game as open_game
    from playtester.gates import Readiness as Readiness
    from playtester.gates import ready as ready
    from playtester.report.build import Report as Report
    from playtester.scheduler import Playtest as Playtest
    from playtester.scheduler import Result as Result
    from playtester.scheduler import Schedule as Schedule
    from playtester.scheduler import schedule as schedule
    from playtester.settings import Settings as Settings
    from playtester.settings import load_settings as load_settings

__version__ = "0.1.0"

# What `import playtester` offers, and the module that has it. Loaded when it is first used, so that the
# command line stays quick.
_OFFERED: dict[str, str] = {
    "Refused": "playtester.adapters.python.playtester_adapter",
    "open_game": "playtester.games",
    "Report": "playtester.report.build",
    **dict.fromkeys(("Readiness", "ready"), "playtester.gates"),
    "run": "playtester.agents.run",
    # Not in a module called `schedule`: that would take the place of the function.
    **dict.fromkeys(("Playtest", "Result", "Schedule", "schedule"), "playtester.scheduler"),
    "Settings": "playtester.settings",
    "load_settings": "playtester.settings",
    **dict.fromkeys(
        "Action Game GameInfo Observation Status UnknownAction "
        "GameCrashed GameError GameHung GameNotStarted ProtocolError".split(),
        "playtester.game",
    ),
}

__all__ = ["__version__", *_OFFERED]  # noqa: PLE0604 - all of them are texts; a test compares both lists


def __getattr__(name: str) -> Any:
    if name not in _OFFERED:
        raise AttributeError(f"module 'playtester' has no attribute {name!r}")
    return getattr(importlib.import_module(_OFFERED[name]), name)


def __dir__() -> list[str]:
    return sorted({*globals(), *_OFFERED})
