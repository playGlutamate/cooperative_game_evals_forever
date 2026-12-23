"""Every block, item, tool and recipe. Tables only, no behaviour."""

from __future__ import annotations

from dataclasses import dataclass

# --- The world's size. Index of a block: x + X * (z + Z * y), so y is the slowest and x the fastest. ---
SX, SY, SZ = 64, 48, 64
ROW = SX
LAYER = SX * SZ
VOLUME = LAYER * SY


@dataclass(frozen=True, slots=True)
class Block:
    """`letter` stands for the block in an observation. `hardness` 0 means that it cannot be mined."""

    name: str
    letter: str
    solid: bool = True
    hardness: int = 0
    tool: str = ""  # the kind of tool that makes it faster
    tier: int = 0  # the lowest tool tier that can mine it at all
    drop: tuple[str, int] | None = None


BLOCKS: tuple[Block, ...] = (
    Block("air", ".", solid=False),
    Block("bedstone", "X"),
    Block("stone", "s", hardness=8, tool="pick", tier=1, drop=("stone", 1)),
    Block("dirt", "d", hardness=2, drop=("dirt", 1)),
    Block("grass", "g", hardness=2, drop=("dirt", 1)),
    Block("sand", "a", hardness=2, drop=("sand", 1)),
    Block("water", "~", solid=False),
    Block("log", "L", hardness=6, tool="axe", drop=("log", 1)),
    Block("leaves", "l", hardness=1),
    Block("pale_log", "P", hardness=6, tool="axe", drop=("log", 1)),
    Block("amber_leaves", "p", hardness=1),
    Block("plank", "k", hardness=4, tool="axe", drop=("plank", 1)),
    Block("workbench", "W", hardness=4, tool="axe", drop=("workbench", 1)),
    Block("furnace", "F", hardness=8, tool="pick", tier=1, drop=("furnace", 1)),
    Block("torch", "t", solid=False, hardness=1, drop=("torch", 1)),
    Block("coal_ore", "c", hardness=9, tool="pick", tier=1, drop=("coal", 1)),
    Block("iron_ore", "i", hardness=12, tool="pick", tier=2, drop=("iron_ore", 1)),
    Block("deeprock", "D", hardness=20, tool="pick", tier=3, drop=("stone", 1)),
    Block("rootrock", "r", hardness=10, tool="pick", tier=1, drop=("stone", 1)),
    Block("moss", "m", hardness=3, drop=("dirt", 1)),
    Block("root", "R"),
    Block("heartroot", "H"),
    Block("glowcap", "o", solid=False, hardness=1, drop=("glowcap", 1)),
    Block("ember", "e", solid=False),
    Block("berry_bush", "b", hardness=1, drop=("berry", 3)),
    Block("bare_bush", "u", hardness=1),
    Block("tall_grass", "'", solid=False, hardness=1),
    Block("flower_red", "f", solid=False, hardness=1),
    Block("flower_blue", "v", solid=False, hardness=1),
    Block("sapling", "T"),
    Block("blossom", "B", hardness=1),
    Block("heartwood", "h"),
    Block("snow", "n", hardness=2, drop=("dirt", 1)),
    Block("blight", "x", hardness=2, drop=("dirt", 1)),
    Block("gall", "G", hardness=30, tool="pick", tier=3),
)

PALETTE: tuple[str, ...] = tuple(b.name for b in BLOCKS)
ID: dict[str, int] = {b.name: i for i, b in enumerate(BLOCKS)}
LETTERS = bytes(ord(b.letter) for b in BLOCKS) + b"?" * (256 - len(BLOCKS))
SOLID = bytes(b.solid for b in BLOCKS)
# What a block can be placed into, and what a mined block may leave behind it.
REPLACEABLE = frozenset(ID[n] for n in ("air", "water", "ember", "tall_grass", "flower_red", "flower_blue"))
PLANTS = bytes(b.name in {"tall_grass", "flower_red", "flower_blue", "glowcap", "torch"} for b in BLOCKS)

AIR = ID["air"]
WATER = ID["water"]
EMBER = ID["ember"]

PLACEABLE: dict[str, int] = {
    n: ID[n] for n in ("dirt", "stone", "sand", "log", "plank", "workbench", "furnace", "torch", "glowcap")
}
LIGHTS = frozenset({ID["torch"], ID["glowcap"]})


@dataclass(frozen=True, slots=True)
class Tool:
    kind: str
    tier: int
    speed: int  # progress for each step of mining a block that suits it


TOOLS: dict[str, Tool] = {
    "wood_pick": Tool("pick", 1, 2),
    "stone_pick": Tool("pick", 2, 3),
    "iron_pick": Tool("pick", 3, 5),
    "wood_axe": Tool("axe", 1, 2),
    "stone_axe": Tool("axe", 2, 3),
}
WEAPONS: dict[str, int] = {"iron_sword": 7, "stone_sword": 4, "stone_axe": 3, "wood_axe": 2}
BARE_HANDS = 1
ARMOUR: tuple[str, ...] = ("iron_helm", "iron_plate", "iron_boots")
FOOD: dict[str, int] = {"cooked_meat": 8, "meat": 3, "glowcap": 3, "berry": 2}


@dataclass(frozen=True, slots=True)
class Recipe:
    needs: tuple[tuple[str, int], ...]
    makes: int = 1
    station: str = ""


RECIPES: dict[str, Recipe] = {
    "plank": Recipe((("log", 1),), makes=4),
    "workbench": Recipe((("plank", 6),)),
    "wood_pick": Recipe((("plank", 4),), station="workbench"),
    "wood_axe": Recipe((("plank", 3),), station="workbench"),
    "stone_pick": Recipe((("stone", 4), ("plank", 2)), station="workbench"),
    "stone_axe": Recipe((("stone", 3), ("plank", 2)), station="workbench"),
    "stone_sword": Recipe((("stone", 3), ("plank", 1)), station="workbench"),
    "furnace": Recipe((("stone", 10),), station="workbench"),
    "torch": Recipe((("coal", 1), ("plank", 1)), makes=4),
    "cooked_meat": Recipe((("meat", 1), ("plank", 1)), station="furnace"),
    "ingot": Recipe((("iron_ore", 1), ("coal", 1)), station="furnace"),
    "iron_pick": Recipe((("ingot", 4), ("plank", 2)), station="workbench"),
    "iron_sword": Recipe((("ingot", 4), ("plank", 1)), station="workbench"),
    "iron_helm": Recipe((("ingot", 5),), station="workbench"),
    "iron_plate": Recipe((("ingot", 7),), station="workbench"),
    "iron_boots": Recipe((("ingot", 4),), station="workbench"),
}

MILESTONES: tuple[str, ...] = (
    "wood",
    "workbench",
    "stone_tools",
    "first_night",
    "iron",
    "armour",
    "rootworld",
    "boss_down",
    "bloom",
)
