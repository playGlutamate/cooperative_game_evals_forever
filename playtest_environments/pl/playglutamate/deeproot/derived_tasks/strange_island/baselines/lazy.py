"""Bots with the hands of the solution that do not find out how things are made here, and one that is told.

All but `Knows` learn which picks and which food are no good, as the solution does. So the table in the README
shows what reading the game's words about a spoiled craft is worth, and nothing else.
"""

from __future__ import annotations

import sys
from itertools import product
from pathlib import Path

TASK = Path(__file__).resolve().parents[1] / "task"
for folder in (TASK / "shared", TASK / "solution" / "bot", TASK.parents[2] / "environment", TASK.parents[7]):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from bot import LETTER, Bot, Planner  # noqa: E402
from deeproot.blocks import RECIPES  # noqa: E402
from island import RANGES, Rules  # noqa: E402

NORMAL = {item: dict(recipe.needs) for item, recipe in RECIPES.items()}


class ByTheBook(Planner):
    def use(self, item: str) -> dict[str, int]:
        return NORMAL[item]


class Generous(Planner):
    """The materials of the normal game, as much of each as any island asks for."""

    def use(self, item: str) -> dict[str, int]:
        r = RANGES[item]
        return {name: r.amount[1] if name in r.main else r.extra[1] for name in NORMAL[item]}


class InTurn(Planner):
    """One guess after the other, with the largest amounts. It hears only that a guess was wrong."""

    def __init__(self) -> None:
        super().__init__()
        self.turn: dict[str, int] = {}

    def guesses(self, item: str) -> list[dict[str, int]]:
        r = RANGES[item]
        alone = [{name: r.amount[1]} for name in r.main if r.second < 1]
        pairs = product(r.main, r.also)
        return alone + [{one: r.amount[1], other: r.extra[1]} for one, other in pairs if one != other]

    def use(self, item: str) -> dict[str, int]:
        guesses = self.guesses(item)
        return guesses[self.turn.get(item, 0) % len(guesses)]

    def told(self, item: str, use: dict[str, int], parts: list[str]) -> None:
        self.turn[item] = self.turn.get(item, 0) + 1


class SmallFirst(InTurn):
    """All guesses there are, the smallest first."""

    def guesses(self, item: str) -> list[dict[str, int]]:
        r = RANGES[item]
        amounts, extras = range(r.amount[0], r.amount[1] + 1), range(r.extra[0], r.extra[1] + 1)
        found = [{name: n} for name in r.main for n in amounts if r.second < 1]
        found += [
            {one: n, other: k}
            for one, n, other, k in product(r.main, amounts, r.also, extras)
            if one != other
        ]
        return sorted(found, key=lambda use: sum(use.values()))


class Knows(Planner):
    """Is told the rules of the island. No submitted bot can be."""

    def __init__(self, rules: Rules) -> None:
        super().__init__()
        self.rules = rules
        self.meals = {name: feeds for name, feeds in rules.food.items() if feeds}
        for name, tier in rules.tiers.items():
            hardness, kind, _ = self.hard[LETTER[name]]
            self.hard[LETTER[name]] = hardness, kind, tier

    def use(self, item: str) -> dict[str, int]:
        return self.rules.recipes[item]


LAZY = {"by the book": ByTheBook, "generous": Generous, "in turn": InTurn, "small first": SmallFirst}
SOLUTION = Bot
