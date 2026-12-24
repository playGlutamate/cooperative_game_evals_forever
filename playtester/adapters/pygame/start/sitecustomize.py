"""Python runs this file before the game, because `playtester` puts its folder on PYTHONPATH.

As soon as the game imports Pygame, the adapter takes its place. The game's own files stay as they are, and it
runs with its own Python and packages, however it is started.
"""

from __future__ import annotations

import os
import sys

if os.environ.get("PLAYTESTER_ADDRESS"):
    import importlib.util
    import random
    from importlib.machinery import ModuleSpec
    from types import ModuleType

    _adapters = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path += [os.path.join(_adapters, "pygame"), os.path.join(_adapters, "python")]
    # the same dice each time, so that a playtest can be repeated
    random.seed(0)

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

    sys.meta_path.insert(0, _WhenPygameComes())
