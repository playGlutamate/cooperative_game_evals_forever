"""`python -m playtester.adapters.python my_game:MyGame` plays that object or class as a program of its own.

So games that call their modules the same can be played side by side, and one that crashes harms no other.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playtester.adapters.python.plain import as_game
from playtester.adapters.python.playtester_adapter import serve
from playtester.errors import PlaytesterError
from playtester.games import find_object
from playtester.settings import GameSettings, Settings


def main() -> None:
    settings = Settings(Path.cwd(), GameSettings(python=sys.argv[1]))
    try:
        found = find_object(settings)
    except PlaytesterError as error:
        sys.exit(error.message)  # Its last line says what is wrong, and is what the tester shows.
    if not serve(as_game(found)):
        sys.exit("This is started by playtester. To play yourself: playtester play")


if __name__ == "__main__":
    main()
