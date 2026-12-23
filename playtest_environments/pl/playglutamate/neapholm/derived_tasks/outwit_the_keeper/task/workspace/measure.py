"""How much better your plan holds your island than the keeper does: `python measure.py island.json`.

`--luck 8` lets the keeper try with other luck. It took us about 20 seconds.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from islands import BadDesignError, Design, carry_out, read_design
from keeper import Game, score, search
from neapholm.engine import GOAL, Island

SEARCHES, GAMES = 8, 100
MARK = 20


@dataclass(frozen=True, slots=True)
class Measured:
    island: Island
    """Yours, after your plan."""
    keeper: Game
    """The best game the keeper found."""
    searches: tuple[int, ...]
    """How many people each search of the keeper ends with."""

    @property
    def people(self) -> int:
        return self.island.hands

    @property
    def margin(self) -> int:
        return self.people - max(self.searches)

    @property
    def problem(self) -> str:
        if self.people < GOAL:
            return f"your plan ends with {self.people} people, and it takes {GOAL} to win"
        if max(self.searches) >= GOAL:
            return f"the keeper wins too, with {max(self.searches)} people"
        if self.margin < MARK:
            return f"your plan is {self.margin} people ahead, and it takes {MARK}"
        return ""


def measure(design: Design, luck: int = 0) -> Measured:
    island, _ = carry_out(design)
    try:
        games = [search(design.island, GAMES, n) for n in range(luck, luck + SEARCHES)]
    except Exception as error:
        # A keeper that breaks down has not lost.
        raise BadDesignError(f"the keeper cannot play this island: {error!r}") from error
    return Measured(island, max(games, key=score), tuple(game.island.hands for game in games))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("file", type=Path)
    parser.add_argument("--luck", type=int, default=0)
    args = parser.parse_args()
    try:
        found = measure(read_design(args.file), args.luck)
    except BadDesignError as error:
        sys.exit(f"cannot measure this: {error}")
    print(json.dumps(as_json(found)))


def as_json(found: Measured) -> dict[str, object]:
    answer: dict[str, object] = {
        "margin": found.margin,
        "people": found.people,
        "keeper": max(found.searches),
        "searches": list(found.searches),
    }
    return {**answer, "problem": found.problem} if found.problem else answer


if __name__ == "__main__":
    main()
