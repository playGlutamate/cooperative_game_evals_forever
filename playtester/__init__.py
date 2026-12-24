"""Let any agent playtest a game made in any engine."""

from __future__ import annotations

import importlib
from typing import Any

__version__ = "0.1.0.dev0"

# What `import playtester` offers, and the module that has it. Loaded when it is first used, so that the
# command line stays quick.
_OFFERED: dict[str, str] = {
    "Refused": "playtester.adapters.python.playtester_adapter",
    "open_game": "playtester.games",
    "Report": "playtester.report.build",
    "run": "playtester.agents.run",
    "Settings": "playtester.settings",
    "load_settings": "playtester.settings",
    **dict.fromkeys(
        "Action Game GameInfo Observation Status UnknownAction "
        "GameCrashed GameError GameHung GameNotStarted ProtocolError".split(),
        "playtester.game",
    ),
}

__all__ = ["__version__"]


def __getattr__(name: str) -> Any:
    if name not in _OFFERED:
        raise AttributeError(f"module 'playtester' has no attribute {name!r}")
    return getattr(importlib.import_module(_OFFERED[name]), name)


def __dir__() -> list[str]:
    return sorted({*globals(), *_OFFERED})
