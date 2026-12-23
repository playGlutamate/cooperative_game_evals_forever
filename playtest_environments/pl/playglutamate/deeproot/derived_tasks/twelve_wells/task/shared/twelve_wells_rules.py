"""Twelve fields, a spring under each, and four keepers who each carry a dowsing rod.

A rod says where the spring of a field is. One of the four is wrong, always in the same way: on clay it reads
some columns too far east. On sand it is right. Nobody is told, and its keeper cannot see it from its own
readings. It shows only when two keepers dowse the same clay field and compare.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

KEEPERS, FIELDS, SIDE = 4, 12, 20
SAND, CLAY = "sand", "clay"
# Four fields of sand. The first is one of them, so that trying all rods there at once shows nothing.
SAND_FIELDS = 4
READINGS, WELLS, ROUNDS = 5, 3, 12
LONGEST = 400
OFF_BY = 3
SEED = 4

type Spot = tuple[int, int]


@dataclass(slots=True)
class Well:
    keeper: int
    spot: Spot


@dataclass(slots=True)
class Village:
    """The whole truth. Keepers take turns, in order. A turn is at most one deed, and then words for all."""

    seed: int = SEED
    round: int = 1
    turn_of: int = 0
    # Whether the one whose turn it is has already dowsed or dug.
    acted: bool = False
    status: str = "playing"
    soil: list[str] = field(default_factory=list)
    springs: list[Spot] = field(default_factory=list)
    wrong: int = 0
    readings_left: list[int] = field(default_factory=lambda: [READINGS] * KEEPERS)
    wells: dict[int, Well] = field(default_factory=dict)
    # For each keeper: who has spoken since its last turn, and what.
    unheard: list[list[tuple[int, str]]] = field(default_factory=lambda: [[] for _ in range(KEEPERS)])

    def __post_init__(self) -> None:
        luck = random.Random(f"twelve wells {self.seed}")
        sandy = {0, *luck.sample(range(1, FIELDS), SAND_FIELDS - 1)}
        self.soil = [SAND if place in sandy else CLAY for place in range(FIELDS)]
        # Far enough west that a wrong reading is still on the field, and gives nothing away.
        self.springs = [(luck.randint(1, SIDE - OFF_BY), luck.randint(1, SIDE)) for _ in range(FIELDS)]
        self.wrong = luck.randrange(KEEPERS)

    def wells_left(self, keeper: int) -> int:
        return WELLS - sum(well.keeper == keeper for well in self.wells.values())

    def why_not_dowse(self, place: int) -> str:
        if self.acted:
            return "you have already done something this turn. Now call say"
        if not 0 <= place < FIELDS:
            return f"the fields are numbered 1 to {FIELDS}"
        return "" if self.readings_left[self.turn_of] else "your rod is worn out"

    def dowse(self, place: int) -> Spot:
        self.readings_left[self.turn_of] -= 1
        self.acted = True
        column, row = self.springs[place]
        off = OFF_BY if self.turn_of == self.wrong and self.soil[place] == CLAY else 0
        return column + off, row

    def why_not_dig(self, place: int, spot: Spot) -> str:
        if self.acted:
            return "you have already done something this turn. Now call say"
        if not 0 <= place < FIELDS:
            return f"the fields are numbered 1 to {FIELDS}"
        if not all(1 <= n <= SIDE for n in spot):
            return f"columns and rows go from 1 to {SIDE}"
        if place in self.wells:
            return f"field {place + 1} already has its well"
        return "" if self.wells_left(self.turn_of) else f"you have dug your {WELLS} wells"

    def dig(self, place: int, spot: Spot) -> None:
        self.wells[place] = Well(self.turn_of, spot)
        self.acted = True

    def say(self, words: str) -> None:
        """Ends the turn."""
        for keeper in range(KEEPERS):
            if keeper != self.turn_of and words:
                self.unheard[keeper].append((self.turn_of, words))
        self.unheard[self.turn_of] = []
        self.acted = False
        self.turn_of = (self.turn_of + 1) % KEEPERS
        self.round += self.turn_of == 0
        if len(self.wells) == FIELDS or self.round > ROUNDS:
            self.status = "over"

    def with_water(self) -> int:
        return sum(self.springs[place] == well.spot for place, well in self.wells.items())
