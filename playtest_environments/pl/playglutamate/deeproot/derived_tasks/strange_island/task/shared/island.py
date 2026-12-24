"""Deeproot on a strange island: the same world and creatures, but other recipes, picks, food and dusk.

`RANGES` says what can differ. `rules_of(number)` draws the rules of one island, and `Island` is the game with
them. The normal game is not changed: the engine sees the strange rules only while an island takes its step.
"""

from __future__ import annotations

import random
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import Any

import deeproot.engine as engine
from deeproot.blocks import BLOCKS, FOOD, ID, RECIPES, Recipe
from deeproot.engine import Game, Player


@dataclass(frozen=True, slots=True)
class Range:
    """What a recipe can be: one of `main`, and with the chance `second` also one other material of `also`."""

    main: tuple[str, ...]
    amount: tuple[int, int]
    also: tuple[str, ...] = ()
    extra: tuple[int, int] = (0, 0)
    second: float = 0.0


SOFT = ("plank", "log", "dirt")
ANY = ("stone", "plank", "log", "coal", "dirt")
FUEL = ("coal", "log", "plank")
RANGES: dict[str, Range] = {
    "plank": Range(("log",), (1, 2)),
    "workbench": Range(("plank", "log"), (3, 8)),
    "wood_pick": Range(("plank", "log"), (2, 6), SOFT, (1, 3), 0.5),
    "wood_axe": Range(("plank", "log"), (2, 6), SOFT, (1, 3), 0.5),
    "stone_pick": Range(("stone",), (2, 6), SOFT, (1, 3), 0.8),
    "stone_axe": Range(("stone",), (2, 6), SOFT, (1, 3), 0.8),
    "stone_sword": Range(("stone",), (2, 6), SOFT, (1, 3), 0.8),
    "furnace": Range(("stone",), (6, 14), SOFT, (1, 4), 0.5),
    "torch": Range(("coal",), (1, 1), ("log", "plank"), (1, 2), 1.0),
    "cooked_meat": Range(("meat",), (1, 1), FUEL, (1, 2), 1.0),
    "ingot": Range(("iron_ore",), (1, 1), FUEL, (1, 2), 1.0),
    "iron_pick": Range(("ingot",), (3, 7), ANY, (1, 3), 0.6),
    "iron_sword": Range(("ingot",), (3, 7), ANY, (1, 3), 0.6),
    "iron_helm": Range(("ingot",), (3, 7), ANY, (1, 3), 0.6),
    "iron_plate": Range(("ingot",), (3, 7), ANY, (1, 3), 0.6),
    "iron_boots": Range(("ingot",), (3, 7), ANY, (1, 3), 0.6),
}
# The weakest pick that cuts it: 1 is wood, 2 is stone, 3 is iron.
TIERS = {"coal_ore": (1, 2), "iron_ore": (1, 2), "deeprock": (2, 3), "gall": (2, 3)}
FEEDS = (2, 8)
MAY_MAKE_ILL = ("berry", "meat", "glowcap")  # one of them does
ILLNESS = 4  # health
DUSKS = (0.62, 0.85)
MOST_KINDS = 8  # in one craft


@dataclass(frozen=True, slots=True)
class Rules:
    recipes: dict[str, dict[str, int]]
    tiers: dict[str, int]
    food: dict[str, int]  # 0 for the one that makes ill
    dusk: float

    def to_json(self) -> dict[str, Any]:
        return {"recipes": self.recipes, "tiers": self.tiers, "food": self.food, "dusk": self.dusk}


def rules_of(number: int) -> Rules:
    rng = random.Random(f"strange island {number}")
    recipes = {}
    for item, r in RANGES.items():
        main = rng.choice(r.main)
        recipes[item] = {main: rng.randint(*r.amount)}
        others = [name for name in r.also if name != main]
        if others and rng.random() < r.second:
            recipes[item][rng.choice(others)] = rng.randint(*r.extra)
    ill = rng.choice(MAY_MAKE_ILL)
    food = {name: 0 if name == ill else rng.randint(*FEEDS) for name in FOOD}
    tiers = {name: rng.randint(*tier) for name, tier in TIERS.items()}
    return Rules(recipes, tiers, food, round(rng.uniform(*DUSKS), 3))


def materials(use: object) -> dict[str, int]:
    """What a player puts in, or a ValueError if it is no such thing."""
    if not isinstance(use, dict) or not 0 < len(use) <= MOST_KINDS:
        raise ValueError(f"use must name 1 to {MOST_KINDS} materials, as in {{'plank': 2}}")
    if not all(isinstance(name, str) and type(n) is int and n > 0 for name, n in use.items()):
        raise ValueError("use must give a whole number above 0 for each material")
    return dict(use)


class Island(Game):
    def __init__(self, seed: int, rules: Rules) -> None:
        self.rules = rules
        self._blocks = tuple(replace(b, tier=rules.tiers.get(b.name, b.tier)) for b in BLOCKS)
        self._actions = engine._DO | {"craft": Island._craft, "eat": Island._eat}
        super().__init__(seed)

    def step(self, name: str, args: dict[str, Any] | None = None, player: int = 0) -> bool:
        with self._own_rules():
            return super().step(name, args, player)

    @contextmanager
    def _own_rules(self) -> Iterator[None]:
        names = ("BLOCKS", "FOOD", "DUSK", "_DO")
        before = [getattr(engine, name) for name in names]
        own = (self._blocks, self.rules.food, self.rules.dusk, self._actions)
        try:
            for name, value in zip(names, own, strict=True):
                setattr(engine, name, value)
            yield
        finally:
            for name, value in zip(names, before, strict=True):
                setattr(engine, name, value)

    def _refuse(self, why: str) -> bool:
        block = why.partition(" needs a pick of tier ")[0]
        return super()._refuse(f"{block}: your pick is too weak" if block in TIERS else why)

    def _craft(self, p: Player, args: dict[str, Any]) -> bool:
        item = args.get("item")
        if not isinstance(item, str) or item not in RECIPES:
            raise ValueError(f"item must be one of {', '.join(RECIPES)}")
        use, need, normal = materials(args.get("use")), self.rules.recipes[item], RECIPES[item]
        if any(p.inventory.get(name, 0) < n for name, n in use.items()):
            return self._refuse("you do not have what you want to put in")
        if normal.station and not self._near(p, ID[normal.station]):
            return self._refuse(f"{item} needs a {normal.station} within 4 blocks")
        if item in p.worn:
            return self._refuse(f"already wearing {item}")
        wrong = [f"{name} has no place in it" for name in use if name not in need]
        wrong += [f"too little {name}" for name in use if use[name] < need.get(name, 0)]
        wrong += ["something is missing"] if need.keys() - use.keys() else []
        if wrong:
            for name, n in use.items():
                self._take(p, name, n)
            self._event("spoiled", item=item)
            return self._refuse(f"{item} spoiled: {', '.join(wrong)}")
        engine.RECIPES = RECIPES | {item: Recipe(tuple(use.items()), normal.makes, normal.station)}
        try:
            return super()._craft(p, args)
        finally:
            engine.RECIPES = RECIPES

    def _eat(self, p: Player, args: dict[str, Any]) -> bool:
        done = super()._eat(p, args)
        if done and not self.rules.food[p.held]:
            self._hurt(p, ILLNESS, "bad food", armour=False)
            self.message = f"the {p.held} made you ill"
        return done
