"""Finds the modules of a folder by themselves, so that a new command or check is one new file."""

from __future__ import annotations

import importlib
import pkgutil
from types import ModuleType


def names(package: str) -> list[str]:
    """The modules in `package`, without the ones that start with an underscore."""
    folder = importlib.import_module(package).__path__
    return sorted(m.name for m in pkgutil.iter_modules(folder) if not m.name.startswith("_"))


def load(package: str, name: str) -> ModuleType:
    return importlib.import_module(f"{package}.{name}")


def load_all(package: str) -> list[ModuleType]:
    """Sorted by each module's ORDER, then by name."""
    modules = [load(package, name) for name in names(package)]
    return sorted(modules, key=lambda module: (getattr(module, "ORDER", 50), module.__name__))
