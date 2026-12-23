"""Command line: serve the playable page, or press buttons headlessly and print the result."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dendrology_battle.cartridge import ROM
from dendrology_battle.emulator import EmulatorError
from dendrology_battle.env import CHOICE_LETTERS, CHOOSE, LETTERS, DendrologyBattle
from dendrology_battle.server import DEFAULT_PORT, serve
from interfaces.environment import Action
from interfaces.serialization import JsonObject

RESULTS = {"won": "The Eastern white pine won.", "lost": "The Ginkgo won."}


def parse_moves(text: str) -> list[Action]:
    """Read letters such as `AALA3`, or a JSON list of button names and action objects."""
    text = text.strip()
    if text.startswith("["):
        items = json.loads(text)
        return [Action(item) if isinstance(item, str) else Action.from_json(item) for item in items]
    letters = "".join(text.split()).upper()
    if unknown := sorted(set(letters) - set(LETTERS) - set(CHOICE_LETTERS)):
        raise ValueError(f"unknown move {unknown[0]!r}: use {' '.join(LETTERS)}, and 1 to 5 for the ginkgo")
    return [
        Action(LETTERS[letter]) if letter in LETTERS else Action(CHOOSE, 1, {"choice": int(letter)})
        for letter in letters
    ]


def play(actions: list[Action], rom: Path = ROM, *, versus: bool = False, seed: int = 0) -> JsonObject:
    env = DendrologyBattle(rom, versus=versus)
    env.reset(seed)
    for action in actions:
        env.step(action)
    return env.view()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="dendrology_battle", description=__doc__)
    parser.add_argument("--moves", help="run these moves without a server; `-` reads them from stdin")
    parser.add_argument("--versus", action="store_true", help="a second person chooses for the ginkgo")
    parser.add_argument("--seed", type=int, default=0, help="another battle; 0 is the game's own")
    parser.add_argument("--rom", type=Path, default=ROM, help="another build of the battle")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="port for the playable page")
    args = parser.parse_args(argv)
    try:
        if args.moves is None:
            if result := serve(args.port, versus=args.versus, seed=args.seed, rom=args.rom):
                print(RESULTS[result.value])
            return
        text = sys.stdin.read() if args.moves == "-" else args.moves
        view = play(parse_moves(text), args.rom, versus=args.versus, seed=args.seed)
    except (EmulatorError, FileNotFoundError) as error:
        sys.exit(str(error))
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))
    print(json.dumps(view))


if __name__ == "__main__":
    main()
