"""Python runs this file before the game, because `playtester` puts its folder on PYTHONPATH.

It loads the adapter for a game made with Pygame, or for one that talks to the player with print() and
input(). The game's own files stay as they are, and it runs with its own Python and packages, however it is
started.
"""

from __future__ import annotations

import os
import sys

_adapter = os.environ.get("PLAYTESTER_ADAPTER")
if _adapter and os.environ.get("PLAYTESTER_ADDRESS"):
    import importlib.util
    import random
    from importlib.machinery import ModuleSpec
    from types import ModuleType

    _adapters = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path += [os.path.join(_adapters, _adapter), os.path.join(_adapters, "python")]
    # the same dice each time, so that a playtest can be repeated
    random.seed(int(os.environ.get("PLAYTESTER_SEED") or 0))

    class _WhenPygameComes:
        def find_spec(self, name: str, path: object = None, target: object = None) -> ModuleSpec | None:
            if name != "pygame":
                return None
            sys.meta_path.remove(self)
            spec = importlib.util.find_spec("pygame")
            if spec is None or spec.loader is None:
                return spec
            load = spec.loader.exec_module

            def load_and_connect(module: ModuleType) -> None:
                load(module)
                import playtester_pygame

                playtester_pygame.connect()

            spec.loader.exec_module = load_and_connect  # type: ignore[method-assign]
            return spec

    if _adapter == "pygame":
        sys.meta_path.insert(0, _WhenPygameComes())
    elif _adapter == "console":
        import playtester_console

        playtester_console.connect()
