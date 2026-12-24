"""Python, and this package itself."""

from __future__ import annotations

import sys

from playtester import __version__
from playtester.checks import Need, Place
from playtester.install import package

TITLE = "This machine"
ORDER = 10
OLDEST = (3, 11)


def needs(place: Place) -> list[Need]:
    python = ".".join(map(str, sys.version_info[:3]))
    fix = f"uv tool install --python 3.12 {package()}"
    return [
        Need("playtester", ok=True, detail=__version__),
        Need("Python 3.11 or newer", sys.version_info >= OLDEST, python, fix),
    ]
