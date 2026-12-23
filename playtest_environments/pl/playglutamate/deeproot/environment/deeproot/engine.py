"""The rules. One `step` is one action by every player followed by one tick of the world.

Rules never read a clock or a file. Everything that changes lives in `Game`, and `to_json` holds all of it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from deeproot.blocks import (
    AIR,
    ARMOUR,
    BARE_HANDS,
    BLOCKS,
    EMBER,
    FOOD,
    ID,
    LAYER,
    LETTERS,
    LIGHTS,
    MILESTONES,
    PALETTE,
    PLACEABLE,
    PLANTS,
    RECIPES,
    REPLACEABLE,
    ROW,
    SOLID,
    SX,
    SY,
    SZ,
    TOOLS,
    WATER,
    WEAPONS,
)
from deeproot.worldgen import SEAL_LOW, Rng, World, generate
from interfaces.serialization import JsonObject

DAY_STEPS = 800
DAWN, DUSK = 0.25, 0.75
START_OF_DAY = 0.3
MAX_STEPS = 12_000
MAX_HEALTH = MAX_FOOD = 20
FOOD_EVERY = 80
HEAL_EVERY = 20
REACH = 20  # squared distance from the eyes to the middle of a block
STRIKE = 7  # squared distance at which a blow lands
BLIGHT_EVERY = 6  # steps between wounds from the Rootworld's air without full armour
GROW_STEPS = 60
BLOOM_DAY = 0.32
SENSE = (8, 6, 8)  # how far a player feels the blocks around, along x, y and z

DIRECTIONS: dict[str, tuple[int, int, int]] = {  # dx, dz, yaw
    "north": (0, -1, 0),
    "east": (1, 0, 90),
    "south": (0, 1, 180),
    "west": (-1, 0, 270),
}
# Rules for games with more than one player.
GRIP_LIMIT = 30  # steps that one player can hold the heartroot before it slips
GRIP_REACH = 2
SAY_LIMIT = 60  # characters
SIDES = (1, -1, ROW, -ROW, LAYER, -LAYER)
ACTIONS = ("move", "mine", "place", "craft", "attack", "eat", "plant", "wait")
TOGETHER_ACTIONS = (*ACTIONS, "hold")


@dataclass(frozen=True, slots=True)
class Kind:
    health: int
    damage: int
    pace: int  # steps between moves
    tall: int = 1
    sight: int = 0  # how far it notices a player; 0 never attacks


KINDS: dict[str, Kind] = {
    "puffling": Kind(6, 0, 6),
    "glowmoth": Kind(1, 0, 3),
    "husk": Kind(14, 3, 2, tall=2, sight=18),
    "rootling": Kind(10, 4, 2, sight=14),
    "gnaw": Kind(200, 8, 1),
    "gnaw_segment": Kind(200, 3, 1),
}
STRIKE_PAUSE = 8  # steps between two blows of the same creature
SWING_PAUSE = 3  # steps between two blows of a player
SEGMENTS = 7
BOSS_PHASES = {"circle": 26, "charge": 16, "stunned": 14}


@dataclass(slots=True)
class Player:
    x: int
    y: int
    z: int
    yaw: int = 0
    pitch: int = 0
    health: int = MAX_HEALTH
    food: int = MAX_FOOD
    held: str = ""
    act: str = "idle"
    fallen: int = 0
    ready: int = 0  # the first step at which the player can strike again
    target: int = -1  # index of the block being mined
    progress: int = 0
    worn: list[str] = field(default_factory=list)
    inventory: dict[str, int] = field(default_factory=dict)
    # Only games for several players use, save and show these.
    strain: int = 0
    slipped: bool = False
    gripped: int = -10  # the last step in which this player held the heartroot
    grip: int = -1  # index of the heartroot block held in that step
    said: str = ""


@dataclass(slots=True)
class Mob:
    id: int
    kind: str
    x: int
    y: int
    z: int
    health: int
    yaw: int = 0
    act: str = "idle"
    ready: int = 0


@dataclass(slots=True)
class Boss:
    phase: str
    until: int
    aim: tuple[int, int, int]
    trail: list[tuple[int, int, int]]


class Game:
    def __init__(self, seed: int = 0, players: int = 1) -> None:
        if not 1 <= players <= 4:
            raise ValueError("Deeproot is for 1 to 4 players")
        world = self._enter(seed)
        x, y, z = world.spawn
        self.players = [Player(x, y, z - n) for n in range(players)]
        for n, p in enumerate(self.players):
            p.y = self._top(p.x, p.z) + 1 if n else y
        self.rng = Rng.seeded(seed, 9)
        self.step_count = 0
        self.mobs: list[Mob] = []
        self.next_id = 1
        self.edits: dict[int, int] = {}
        self.torches: list[int] = []
        self.latched: list[str] = []  # conditions met, in any order
        self.milestones: list[str] = []  # awarded strictly in order
        self.boss: Boss | None = None
        self.growth = 0
        self.status = "playing"
        self._start_mobs()

    def _enter(self, seed: int) -> World:
        self.seed = seed
        self.world = generate(seed)
        self.blocks = bytearray(self.world.blocks)
        # What happened in the latest step, for films. Not part of the state.
        self.changed: list[tuple[int, int]] = []
        self.events: list[JsonObject] = []
        self.message = ""
        return self.world

    # --- Saving -----------------------------------------------------------------------------------------

    def to_json(self) -> JsonObject:
        return {
            "seed": self.seed,
            "step": self.step_count,
            "status": self.status,
            "rng": self.rng.state,
            "players": [
                {n: getattr(p, n) for n in _PLAYER_NUMBERS}
                | {"worn": list(p.worn), "inventory": dict(p.inventory)}
                | ({n: getattr(p, n) for n in _TOGETHER_FIELDS} if self.together else {})
                for p in self.players
            ],
            "mobs": [[m.id, m.kind, m.x, m.y, m.z, m.health, m.yaw, m.act, m.ready] for m in self.mobs],
            "next_id": self.next_id,
            "edits": [list(self.edits), list(self.edits.values())],
            "torches": list(self.torches),
            "latched": list(self.latched),
            "milestones": list(self.milestones),
            "boss": None
            if self.boss is None
            else [self.boss.phase, self.boss.until, list(self.boss.aim), [list(t) for t in self.boss.trail]],
            "growth": self.growth,
        }

    @classmethod
    def from_json(cls, data: JsonObject) -> Game:
        game = cls.__new__(cls)
        game._enter(int(data["seed"]))
        game.step_count = data["step"]
        game.status = data["status"]
        game.rng = Rng(data["rng"])
        game.players = [
            Player(**{**p, "worn": list(p["worn"]), "inventory": dict(p["inventory"])})
            for p in data["players"]
        ]
        game.mobs = [Mob(*m) for m in data["mobs"]]
        game.next_id = data["next_id"]
        game.edits = dict(zip(*data["edits"], strict=True))
        for i, block in game.edits.items():
            game.blocks[i] = block
        game.torches = list(data["torches"])
        game.latched = list(data["latched"])
        game.milestones = list(data["milestones"])
        boss = data["boss"]
        game.boss = (
            None if boss is None else Boss(boss[0], boss[1], tuple(boss[2]), [tuple(t) for t in boss[3]])
        )
        game.growth = data["growth"]
        return game

    # --- Looking ----------------------------------------------------------------------------------------

    @property
    def together(self) -> bool:
        return len(self.players) > 1

    @property
    def shell_open(self) -> bool:
        """Somebody holds the heartroot, so a partner's sword can hurt the worm."""
        return self.together and any(p.gripped >= self.step_count - 1 for p in self.players)

    @property
    def day(self) -> float:
        """0 is midnight and 0.5 is noon. While the great tree grows, the sun hurries to the morning."""
        if self.growth:
            planted = (START_OF_DAY + (self.step_count - self.growth + 1) / DAY_STEPS) % 1.0
            return (planted + (BLOOM_DAY - planted) % 1.0 * (self.growth - 1) / GROW_STEPS) % 1.0
        return (START_OF_DAY + self.step_count / DAY_STEPS) % 1.0

    @property
    def is_night(self) -> bool:
        return not DAWN <= self.day < DUSK

    @property
    def galls_left(self) -> int:
        gall = ID["gall"]
        return sum(self.blocks[i] == gall for i in self.world.galls)

    def observe(self, player: int = 0) -> JsonObject:
        """What one player knows. Never the seed, the lair or anything out of range."""
        p = self.players[player]
        rx, ry, rz = SENSE
        x0, x1 = max(0, p.x - rx), min(SX, p.x + rx + 1)
        y0, y1 = max(0, p.y - ry), min(SY, p.y + ry + 1)
        z0, z1 = max(0, p.z - rz), min(SZ, p.z + rz + 1)
        blocks, wide = self.blocks, x1 - x0
        rows = [
            blocks[i : i + wide]
            for y in range(y0, y1)
            for i in range(x0 + ROW * z0 + LAYER * y, x0 + ROW * z1 + LAYER * y, ROW)
        ]
        return {
            "step": self.step_count,
            "steps_left": MAX_STEPS - self.step_count,
            "day": round(self.day, 4),
            "status": self.status,
            "pos": [p.x, p.y, p.z],
            "health": p.health,
            "food": p.food,
            "inventory": dict(p.inventory),
            "worn": list(p.worn),
            "milestones": list(self.milestones),
            "sapling": list(self.world.sapling),
            "galls_left": self.galls_left,
            "mobs": [
                {"id": m.id, "kind": m.kind, "pos": [m.x, m.y, m.z], "health": m.health, "act": m.act}
                for m in self.mobs
                if abs(m.x - p.x) <= 16 and abs(m.z - p.z) <= 16 and abs(m.y - p.y) <= 10
            ],
            "others": [[q.x, q.y, q.z] for q in self.players if q is not p],
            **(self._partners(p) if self.together else {}),
            "blocks": {
                "origin": [x0, y0, z0],
                "size": [wide, y1 - y0, z1 - z0],
                "cells": b"".join(rows).translate(LETTERS).decode("ascii"),
            },
            "message": self.message,
        }

    def _partners(self, p: Player) -> JsonObject:
        return {
            "player": self.players.index(p),
            "strain": p.strain,
            "slipped": p.slipped,
            "partners": [
                {"pos": [q.x, q.y, q.z], "health": q.health, "act": q.act, "said": q.said}
                for q in self.players
                if q is not p
            ],
        }

    def _top(self, x: int, z: int) -> int:
        """The highest solid block of a column."""
        column = self.blocks[x + ROW * z :: LAYER]
        for y in range(SY - 1, 0, -1):
            if SOLID[column[y]]:
                return y
        return 0

    def _open(self, x: int, y: int, z: int) -> bool:
        return 0 <= x < SX and 0 <= z < SZ and 0 <= y < SY and not SOLID[self.blocks[x + ROW * z + LAYER * y]]

    def _sky(self, x: int, y: int, z: int) -> bool:
        return not self.blocks[x + ROW * z + LAYER * (y + 1) :: LAYER].strip(b"\0")

    def _near(self, p: Player, block: int, reach: int = 4) -> bool:
        x0, x1 = max(0, p.x - reach), min(SX, p.x + reach + 1)
        for y in range(max(0, p.y - 2), min(SY, p.y + 4)):
            for z in range(max(0, p.z - reach), min(SZ, p.z + reach + 1)):
                i = ROW * z + LAYER * y
                if block in self.blocks[i + x0 : i + x1]:
                    return True
        return False

    # --- Changing ---------------------------------------------------------------------------------------

    def _set(self, i: int, block: int) -> None:
        if self.blocks[i] in LIGHTS and i in self.torches:
            self.torches.remove(i)
        self.blocks[i] = block
        self.edits[i] = block
        self.changed.append((i, block))

    def _event(self, kind: str, **details: object) -> None:
        self.events.append({"kind": kind, **details})

    def _who(self, p: Player) -> JsonObject:
        return {"player": self.players.index(p)} if self.together else {}

    def _latch(self, name: str) -> None:
        """Milestones count only in their order: a later one waits until those before it are reached."""
        if name in self.latched:
            return
        self.latched.append(name)
        while len(self.milestones) < len(MILESTONES) and MILESTONES[len(self.milestones)] in self.latched:
            reached = MILESTONES[len(self.milestones)]
            self.milestones.append(reached)
            self._event("milestone", name=reached)

    def _give(self, p: Player, item: str, count: int) -> None:
        p.inventory[item] = p.inventory.get(item, 0) + count
        if item == "log":
            self._latch("wood")

    def _take(self, p: Player, item: str, count: int) -> None:
        left = p.inventory[item] - count
        if left:
            p.inventory[item] = left
        else:
            del p.inventory[item]

    def _hurt(self, p: Player, amount: int, by: str, *, armour: bool = True) -> None:
        if self.growth:  # nothing can go wrong any more once the tree is growing
            return
        if armour:
            amount = max(1, amount - len(p.worn))
        p.health = max(0, p.health - amount)
        p.act = "hurt"
        self._event("hurt", amount=amount, by=by, **self._who(p))
        if p.health == 0 and self.status == "playing":
            self.status = "lost"
            self._event("death", by=by, **self._who(p))

    # --- One step ---------------------------------------------------------------------------------------

    def step(self, name: str, args: JsonObject | None = None, player: int = 0) -> bool:
        """Plays one action. With several players the world ticks after the last of them has acted.

        Returns whether the action did anything. An action that cannot be done costs the step all the same.
        """
        if name not in (TOGETHER_ACTIONS if self.together else ACTIONS):
            raise ValueError(f"unknown action {name!r}")
        if not 0 <= player < len(self.players):
            raise ValueError(f"no player {player}")
        if player == 0:
            self.changed.clear()
            self.events.clear()
        self.message = ""
        if self.status != "playing":
            self.message = "the game is over"
            return False
        p = self.players[player]
        p.act = "idle"
        if self.together:
            self._say(p, args)
        done = _DO[name](self, p, args or {})
        if name != "mine":
            p.target, p.progress = -1, 0
        self._gravity(p)
        if player == len(self.players) - 1:
            self._tick()
        return done

    def _say(self, p: Player, args: JsonObject | None) -> None:
        """Any action can carry a few words, which the partners see from their next observation on."""
        words = (args or {}).get("say")
        if words is None:
            return
        if not isinstance(words, str) or len(words) > SAY_LIMIT:
            raise ValueError(f"say must be a text of at most {SAY_LIMIT} characters")
        p.said = words
        self._event("say", text=words, **self._who(p))

    def _hold(self, p: Player, args: JsonObject) -> bool:
        """Grips the heartroot for one step. The worm's shell opens, but only to the sword of a partner."""
        root = ID["heartroot"]
        reach = range(-GRIP_REACH, GRIP_REACH + 1)
        spot = next(
            (
                (p.x + dx, p.y + 1 + dy, p.z + dz)
                for dy in reach
                for dz in reach
                for dx in reach
                if self._inside((p.x + dx, p.y + 1 + dy, p.z + dz))
                and self.blocks[p.x + dx + ROW * (p.z + dz) + LAYER * (p.y + 1 + dy)] == root
            ),
            None,
        )
        if spot is None:
            return self._refuse("no heartroot within reach")
        if p.slipped:
            return self._refuse("your hands need rest until the strain is 0")
        self._aim(p, spot)
        p.held, p.act, p.gripped = "", "hold", self.step_count
        p.grip = spot[0] + ROW * spot[2] + LAYER * spot[1]
        p.strain += 1
        rivals = [q for q in self.players if q is not p and q.gripped == self.step_count]
        if rivals:  # the root bears one pair of hands: it throws off everybody, and the shell stays shut
            for q in (p, *rivals):
                q.strain, q.slipped, q.gripped = GRIP_LIMIT, True, -10
                self._event("grip_lost", **self._who(q))
            return self._refuse("two of you pulled at once, and the root threw you both off")
        if p.strain >= GRIP_LIMIT:
            p.slipped = True
            self._event("grip_lost", **self._who(p))
        return True

    def _refuse(self, why: str) -> bool:
        self.message = why
        return False

    def _move(self, p: Player, args: JsonObject) -> bool:
        way = args.get("dir")
        if way is None:
            way = next(n for n, d in DIRECTIONS.items() if d[2] == p.yaw)
        if not isinstance(way, str) or way not in DIRECTIONS:
            raise ValueError(f"dir must be one of {', '.join(DIRECTIONS)}")
        dx, dz, p.yaw = DIRECTIONS[way]
        p.pitch = 0
        x, y, z = p.x + dx, p.y, p.z + dz
        if not self._open(x, y, z):
            grounded = not self._open(p.x, y - 1, p.z) or self.blocks[p.x + ROW * p.z + LAYER * y] == WATER
            if not (grounded and self._open(p.x, y + 2, p.z)):
                return self._refuse("blocked")
            y += 1
        if not (self._open(x, y, z) and self._open(x, y + 1, z)):
            return self._refuse("blocked")
        if any(m.x == x and m.z == z and 0 <= m.y - y + KINDS[m.kind].tall - 1 <= 1 for m in self.mobs):
            return self._refuse("a creature is in the way")
        p.x, p.y, p.z, p.act = x, y, z, "move"
        return True

    def _gravity(self, p: Player) -> None:
        here = p.x + ROW * p.z + LAYER * p.y
        if self.blocks[here] == WATER:
            p.fallen = 0
            if self.blocks[here + LAYER] == WATER and self._open(p.x, p.y + 2, p.z):
                p.y += 1
            return
        if not SOLID[self.blocks[here - LAYER]]:
            p.y -= 1
            p.fallen += 1
            if p.act == "idle":
                p.act = "fall"
            here -= LAYER
        if SOLID[self.blocks[here - LAYER]]:
            if p.fallen > 3:
                self._hurt(p, p.fallen - 3, "fall", armour=False)
            p.fallen = 0

    def _spot(self, p: Player, args: JsonObject) -> tuple[int, int, int] | None:
        """The block an action is aimed at: `at`, or else the first solid one in front of the player."""
        at = args.get("at")
        if at is None:
            dx, dz, _ = next(d for d in DIRECTIONS.values() if d[2] == p.yaw)
            spots = [(p.x + dx, p.y + up, p.z + dz) for up in (1, 0, -1)]
            return next((s for s in spots if self._inside(s) and not self._open(*s)), None)
        if not (isinstance(at, list | tuple) and len(at) == 3 and all(type(n) is int for n in at)):
            raise ValueError("at must be three whole numbers: [x, y, z]")
        spot = (at[0], at[1], at[2])
        return spot if self._inside(spot) else None

    @staticmethod
    def _inside(spot: tuple[int, int, int]) -> bool:
        return 0 <= spot[0] < SX and 0 <= spot[1] < SY and 0 <= spot[2] < SZ

    def _aim(self, p: Player, spot: tuple[int, int, int]) -> bool:
        """Turns the player to the spot. False when it is out of reach."""
        dx, dy, dz = spot[0] - p.x, spot[1] - p.y - 1, spot[2] - p.z
        if dx * dx + dy * dy + dz * dz > REACH:
            return False
        if dx or dz:
            p.yaw = (90 if dx > 0 else 270) if abs(dx) > abs(dz) else (180 if dz > 0 else 0)
        flat = max(abs(dx), abs(dz))
        p.pitch = 0 if dy == 0 else (45 if flat else 90) * (1 if dy > 0 else -1)
        return True

    def _mine(self, p: Player, args: JsonObject) -> bool:
        spot = self._spot(p, args)
        if spot is None:
            return self._refuse("nothing to mine there")
        i = spot[0] + ROW * spot[2] + LAYER * spot[1]
        block = BLOCKS[self.blocks[i]]
        if not self._aim(p, spot):
            return self._refuse("out of reach")
        if not block.hardness:
            return self._refuse(f"{block.name} cannot be mined")
        x, y, z = spot
        if block.solid and not any(
            self._open(x + a, y + b, z + c)
            for a, b, c in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0))
        ):
            return self._refuse("buried: clear a block beside it first")
        speed, held, tier = 1, "", 0
        for name, tool in TOOLS.items():
            if tool.kind == block.tool and name in p.inventory and tool.tier > tier:
                speed, held, tier = tool.speed, name, tool.tier
        if tier < block.tier:
            return self._refuse(f"{block.name} needs a {block.tool} of tier {block.tier}")
        p.held, p.act = held, "mine"
        if p.target != i:
            p.target, p.progress = i, 0
        p.progress += speed
        if p.progress < block.hardness:
            return True
        p.target, p.progress = -1, 0
        self._break(p, i, block.name)
        return True

    def _break(self, p: Player, i: int, name: str) -> None:
        drop = BLOCKS[ID[name]].drop
        self._set(i, ID["bare_bush"] if name == "berry_bush" else AIR)
        self._event("break", block=name, **self._who(p))
        if name == "gall":
            self._event("gall", left=self.galls_left)
        if drop:
            item, count = drop
            if self.together and name in {"iron_ore", "coal_ore"}:
                count *= 2  # one world has to arm everybody
            self._give(p, item, count)
        elif name in {"leaves", "amber_leaves"} and self.rng.below(12) == 0:
            self._give(p, "berry", 1)
        above = i + LAYER
        if above < len(self.blocks) and PLANTS[self.blocks[above]]:
            self._set(above, AIR)

    def _place(self, p: Player, args: JsonObject) -> bool:
        name = args.get("block")
        if name is None:
            name = next((n for n in ("dirt", "stone") if n in p.inventory), "dirt")
        if not isinstance(name, str) or name not in PLACEABLE:
            raise ValueError(f"block must be one of {', '.join(PLACEABLE)}")
        if name not in p.inventory:
            return self._refuse(f"no {name} to place")
        at = args.get("at")
        if at is None:
            dx, dz, _ = next(d for d in DIRECTIONS.values() if d[2] == p.yaw)
            args = {"at": [p.x + dx, p.y, p.z + dz]}
        spot = self._spot(p, args)
        if spot is None or not self._aim(p, spot):
            return self._refuse("out of reach")
        x, y, z = spot
        i = x + ROW * z + LAYER * y
        if self.blocks[i] not in REPLACEABLE:
            return self._refuse("something is already there")
        if not any(0 <= i + s < len(self.blocks) and SOLID[self.blocks[i + s]] for s in SIDES):
            return self._refuse("nothing to fix it to")
        solid = SOLID[PLACEABLE[name]]
        if solid:
            for m in self.mobs:
                if m.x == x and m.z == z and 0 <= y - m.y < KINDS[m.kind].tall:
                    return self._refuse("a creature is in the way")
            # Players can stand in the same place. A block under their feet then lifts all of them.
            along = [q for q in self.players if q is not p and (q.x, q.y, q.z) == (p.x, p.y, p.z) == spot]
            for q in self.players:
                if q is not p and q not in along and q.x == x and q.z == z and q.y <= y <= q.y + 1:
                    return self._refuse("a player is in the way")
            if (x, z) == (p.x, p.z) and p.y <= y <= p.y + 1:
                if y != p.y or not self._open(x, y + 2, z):
                    return self._refuse("no room")
                for q in (p, *along):
                    q.y += 1  # jump, and put the block under your own feet
                    q.fallen = 0
        self._take(p, name, 1)
        self._set(i, PLACEABLE[name])
        if PLACEABLE[name] in LIGHTS:
            self.torches.append(i)
        p.held, p.act = name, "place"
        return True

    def _craft(self, p: Player, args: JsonObject) -> bool:
        item = args.get("item", "plank")
        if not isinstance(item, str) or item not in RECIPES:
            raise ValueError(f"item must be one of {', '.join(RECIPES)}")
        recipe = RECIPES[item]
        missing = [f"{n} {name}" for name, n in recipe.needs if p.inventory.get(name, 0) < n]
        if missing:
            return self._refuse(f"{item} needs {', '.join(missing)}")
        if recipe.station and not self._near(p, ID[recipe.station]):
            return self._refuse(f"{item} needs a {recipe.station} within 4 blocks")
        if item in p.worn:
            return self._refuse(f"already wearing {item}")
        for name, n in recipe.needs:
            self._take(p, name, n)
        p.held, p.act = item, "craft"
        self._event("craft", item=item, **self._who(p))
        if item in ARMOUR:
            p.worn.append(item)
            if all(len(q.worn) == len(ARMOUR) for q in self.players):
                self._latch("armour")
            return True
        self._give(p, item, recipe.makes)
        match item:
            case "workbench":
                self._latch("workbench")
            case "stone_pick":
                self._latch("stone_tools")
            case "ingot":
                self._latch("iron")
        return True

    def _attack(self, p: Player, args: JsonObject) -> bool:
        wanted = args.get("id")
        if wanted is not None and type(wanted) is not int:
            raise ValueError("id must be a whole number")
        best, near = None, STRIKE + 1
        for m in self.mobs:
            tall = KINDS[m.kind].tall
            dy = min(abs(m.y + up - p.y - 1) for up in range(tall))
            far = (m.x - p.x) ** 2 + (m.z - p.z) ** 2 + dy * dy
            if far < near and (wanted is None or m.id == wanted):
                best, near = m, far
        if best is None:
            return self._refuse("nothing in reach")
        if self.step_count < p.ready:
            return self._refuse("not ready to strike again")
        self._aim(p, (best.x, best.y, best.z))
        weapon = max((n for n in WEAPONS if n in p.inventory), key=WEAPONS.__getitem__, default="")
        p.held, p.act, p.ready = weapon, "attack", self.step_count + SWING_PAUSE
        self._wound(p, best, WEAPONS.get(weapon, BARE_HANDS))
        return True

    def _wound(self, p: Player, m: Mob, damage: int) -> None:
        if m.kind in {"gnaw", "gnaw_segment"}:
            self._wound_boss(p, m, damage)
            return
        m.health -= damage
        m.act = "hurt"
        if m.health > 0:
            dx, dz = (m.x > p.x) - (m.x < p.x), (m.z > p.z) - (m.z < p.z)
            self._walk(m, dx, dz)
            m.act = "hurt"
            return
        self.mobs.remove(m)
        self._event("kill", mob=m.kind)
        if m.kind == "puffling":
            self._give(p, "meat", 2)

    def _eat(self, p: Player, args: JsonObject) -> bool:
        item = args.get("item")
        if item is None:
            item = next((n for n in FOOD if n in p.inventory), "berry")
        if not isinstance(item, str) or item not in FOOD:
            raise ValueError(f"item must be one of {', '.join(FOOD)}")
        if item not in p.inventory:
            return self._refuse(f"no {item} to eat")
        if p.food >= MAX_FOOD:
            return self._refuse("not hungry")
        self._take(p, item, 1)
        p.food = min(MAX_FOOD, p.food + FOOD[item])
        p.held, p.act = item, "eat"
        return True

    def _plant(self, p: Player, args: JsonObject) -> bool:
        """Gives the heartseed to the sapling. The tree then grows while the players look on."""
        x, y, z = self.world.sapling
        if "heartseed" not in p.inventory:
            return self._refuse("no heartseed to give")
        if not self._aim(p, (x, y, z)):
            return self._refuse("the sapling is out of reach")
        self._take(p, "heartseed", 1)
        p.held, p.act = "heartseed", "plant"
        self.growth = 1
        self._event("grow")
        return True

    def _wait(self, p: Player, args: JsonObject) -> bool:
        return True

    # --- The world's turn -------------------------------------------------------------------------------

    def _tick(self) -> None:
        was_night = self.is_night
        self.step_count += 1
        step = self.step_count
        if self.growth:
            self._grow()
            return
        if was_night != self.is_night:
            self._event("dusk" if self.is_night else "dawn")
            if was_night:
                self._latch("first_night")
                self._rebloom()
        for p in self.players:
            if self.together and p.strain and p.gripped < step - 1:
                p.strain -= 1
                p.slipped = p.slipped and p.strain > 0
            if step % FOOD_EVERY == 0 and p.food:
                p.food -= 1
            if step % HEAL_EVERY == 0:
                if p.food >= 12:
                    p.health = min(MAX_HEALTH, p.health + 1)
                elif p.food == 0:
                    self._hurt(p, 1, "hunger", armour=False)
            here = self.blocks[p.x + ROW * p.z + LAYER * p.y]
            if here == EMBER and step % 2 == 0:
                self._hurt(p, 3, "ember", armour=False)
            if p.y < SEAL_LOW:
                self._latch("rootworld")
                if len(p.worn) < len(ARMOUR) and step % BLIGHT_EVERY == 0:
                    self._hurt(p, 1, "blight", armour=False)
        self._spawn()
        for m in tuple(self.mobs):
            if m.kind != "gnaw_segment" and m.kind != "gnaw":
                self._mob(m)
        if self.boss:
            self._boss_turn(self.boss)
        elif "boss_down" not in self.latched:
            self._wake()
        if self.status == "playing" and step >= MAX_STEPS:
            self.status = "lost"
            self._event("death", by="time")

    def _nearest(self, m: Mob) -> tuple[Player, int]:
        best = min(self.players, key=lambda p: abs(p.x - m.x) + abs(p.z - m.z) + abs(p.y - m.y))
        return best, abs(best.x - m.x) + abs(best.z - m.z)

    def _rebloom(self) -> None:
        """At dawn some bare bushes carry berries again."""
        bare = ID["bare_bush"]
        for i in [i for i, block in self.edits.items() if block == bare]:
            if self.blocks[i] == bare and self.rng.below(2):
                self._set(i, ID["berry_bush"])

    # --- Creatures --------------------------------------------------------------------------------------

    def _add(self, kind: str, x: int, y: int, z: int) -> Mob:
        mob = Mob(self.next_id, kind, x, y, z, KINDS[kind].health)
        self.next_id += 1
        self.mobs.append(mob)
        return mob

    def _start_mobs(self) -> None:
        for _ in range(60):
            if len(self.mobs) >= 12:
                return
            self._herd(self.rng.between(3, SX - 4), self.rng.between(3, SZ - 4))

    def _herd(self, x: int, z: int) -> None:
        y = self._top(x, z)
        if (
            self.blocks[x + ROW * z + LAYER * y] == ID["grass"]
            and self.blocks[x + ROW * z + LAYER * (y + 1)] != WATER
        ):
            self._add("puffling", x, y + 1, z)

    def _spawn(self) -> None:
        """Every few steps, one try to put a creature somewhere out of the light around a player."""
        rng = self.rng
        if self.step_count % 12:
            return
        p = self.players[rng.below(len(self.players))]
        x, z = p.x + rng.between(-18, 18), p.z + rng.between(-18, 18)
        away = max(abs(x - p.x), abs(z - p.z))
        if not (0 < x < SX - 1 and 0 < z < SZ - 1) or away < 9:
            return
        if self.step_count % 300 == 0 and p.y > SEAL_LOW and not self.is_night:
            if sum(m.kind == "puffling" for m in self.mobs) < 12:
                self._herd(x, z)
            return
        hostile = sum(m.kind in {"husk", "rootling"} for m in self.mobs)
        if p.y < SEAL_LOW:
            spots = [y for y in range(2, SEAL_LOW - 1) if self._open(x, y, z) and not self._open(x, y - 1, z)]
            if not spots or self.blocks[x + ROW * z + LAYER * spots[0]] == EMBER:
                return
            if rng.below(3) == 0:
                if sum(m.kind == "glowmoth" for m in self.mobs) < 8:
                    self._add("glowmoth", x, spots[0] + 1, z)
            elif hostile < 4 and not self._lit(x, spots[0], z):
                self._add("rootling", x, spots[0], z)
            return
        if hostile >= 6:
            return
        if self.is_night and p.y > 20:
            y = self._top(x, z) + 1
            here = x + ROW * z + LAYER * y
            if y + 1 < SY and self.blocks[here] != WATER and not self._lit(x, y, z):
                self._add("husk", x, y, z)
            return
        y = p.y + rng.between(-4, 4)  # in caves it is always night
        if (
            SEAL_LOW + 2 < y < SY - 2
            and self._open(x, y, z)
            and self._open(x, y + 1, z)
            and not self._open(x, y - 1, z)
            and self.blocks[x + ROW * z + LAYER * y] != WATER
            and not self._sky(x, y + 1, z)
            and self._top(x, z) > y + 4
            and not self._lit(x, y, z)
        ):
            self._add("husk", x, y, z)

    def _lit(self, x: int, y: int, z: int) -> bool:
        for i in self.torches:
            tx, tz, ty = i % ROW, i // ROW % SZ, i // LAYER
            if abs(tx - x) + abs(ty - y) + abs(tz - z) <= 9:
                return True
        return False

    def _walk(self, m: Mob, dx: int, dz: int) -> bool:
        """One step on foot: up one block at most, and down as far as it goes."""
        if not (dx or dz):
            return False
        if dx and dz:  # creatures take the two halves of a diagonal one after the other
            if (self.step_count // 2 + m.id) % 2:
                dx = 0
            else:
                dz = 0
        m.yaw = (90 if dx > 0 else 270) if dx else (180 if dz > 0 else 0)
        tall = KINDS[m.kind].tall
        x, y, z = m.x + dx, m.y, m.z + dz
        if not self._open(x, y, z):
            y += 1
        if not all(self._open(x, y + up, z) for up in range(tall)):
            return False
        while y > 1 and self._open(x, y - 1, z) and self.blocks[x + ROW * z + LAYER * y] != WATER:
            y -= 1
        if m.y - y > 3 or self.blocks[x + ROW * z + LAYER * y] == EMBER:
            return False
        if any(p.x == x and p.z == z and p.y - tall < y < p.y + 2 for p in self.players):
            return False
        if any(o.x == x and o.z == z and abs(o.y - y) < 2 and o is not m for o in self.mobs):
            return False
        m.x, m.y, m.z, m.act = x, y, z, "walk"
        return True

    def _mob(self, m: Mob) -> None:
        kind, step = KINDS[m.kind], self.step_count
        p, flat = self._nearest(m)
        if m.kind == "glowmoth":
            if flat > 30 or p.y > SEAL_LOW + 4:
                self.mobs.remove(m)
            elif (step + m.id) % kind.pace == 0:
                x = m.x + self.rng.below(3) - 1
                y = min(11, max(4, m.y + self.rng.below(3) - 1))
                z = m.z + self.rng.below(3) - 1
                if self._open(x, y, z):
                    m.x, m.y, m.z, m.act = x, y, z, "walk"
            return
        if not kind.sight:
            if (step + m.id) % kind.pace == 0:
                m.act = "idle"
                if self.rng.below(3) == 0:
                    self._walk(m, *((1, 0), (-1, 0), (0, 1), (0, -1))[self.rng.below(4)])
            return
        if flat > 30 or abs(p.y - m.y) > 16:
            self.mobs.remove(m)
            return
        if m.kind == "husk" and step % 5 == 0 and not self.is_night and self._sky(m.x, m.y + 1, m.z):
            m.health -= 2
            m.act = "burn"
            if m.health <= 0:
                self.mobs.remove(m)
                self._event("kill", mob="husk", by="sun")
                return
        if flat <= 1 and -kind.tall <= m.y - p.y <= 2:
            if step >= m.ready:
                m.ready, m.act = step + STRIKE_PAUSE, "attack"
                self._hurt(p, kind.damage, m.kind)
            return
        if (step + m.id) % kind.pace:
            return
        if m.act != "burn":
            m.act = "idle"
        dx, dz = (p.x > m.x) - (p.x < m.x), (p.z > m.z) - (p.z < m.z)
        if flat > kind.sight:
            self._walk(m, self.rng.below(3) - 1, 0)
        elif not self._walk(m, dx, dz):
            # Try the other axis, and now and then a random way around.
            if self.rng.below(3) == 0:
                dx, dz = self.rng.below(3) - 1, self.rng.below(3) - 1
            self._walk(m, *((0, dz) if abs(p.x - m.x) < abs(p.z - m.z) and dz else (dx, 0)))

    # --- The Gnaw: a giant worm that eats the roots ------------------------------------------------------

    def _wake(self) -> None:
        """The worm leaves its lair for whoever has cut the last gall."""
        if self.step_count % 4 or self.galls_left or all(p.y >= SEAL_LOW for p in self.players):
            return
        lx, ly, lz = self.world.lair
        coil = [(lx + dx, 3, lz + dz) for dx, dz in _COIL[: SEGMENTS + 1]]
        self.boss = Boss("circle", self.step_count + BOSS_PHASES["circle"], (lx, ly, lz), coil)
        self._add("gnaw", *coil[0])
        for spot in coil[1:]:
            self._add("gnaw_segment", *spot)
        self._event("boss", phase="wake")

    def _boss_turn(self, boss: Boss) -> None:
        body = [m for m in self.mobs if m.kind in {"gnaw", "gnaw_segment"}]
        head, step = body[0], self.step_count
        p, _ = self._nearest(head)
        if p.y > SEAL_LOW + 2:  # it does not follow anyone out, and heals while it waits
            head.health = min(KINDS["gnaw"].health, head.health + 1)
            head.act = "sleep"
            return
        if step >= boss.until:
            following = {"circle": "charge", "charge": "stunned", "stunned": "circle"}
            self._phase(boss, following[boss.phase], (p.x, p.y, p.z))
        for m in body:
            m.act = boss.phase
        if boss.phase == "stunned":
            return
        if boss.phase == "circle":
            if step % 2 and abs(p.x - head.x) + abs(p.z - head.z) < 16:
                return
            # Far away it comes straight on. Near, it follows eight waypoints.
            near = abs(p.x - head.x) + abs(p.z - head.z) < 16
            wx, wz = _RING[step // 6 % len(_RING)] if near else (0, 0)
            aim = (p.x + wx, min(11, p.y + 3), p.z + wz)
        else:
            aim = boss.aim
            if (head.x, head.y, head.z) == aim:
                self._phase(boss, "stunned", aim)
                return
        self._slither(boss, head, body, aim)
        for m in body:
            for q in self.players:
                close = abs(m.x - q.x) + abs(m.z - q.z) <= 1 and -1 <= m.y - q.y <= 2
                if close and step >= head.ready and (m is head or boss.phase == "circle"):
                    head.ready = step + STRIKE_PAUSE
                    self._hurt(q, KINDS[m.kind].damage, "gnaw")
                    if m is head and boss.phase == "charge":
                        self._phase(boss, "stunned", aim)
                        return

    def _phase(self, boss: Boss, phase: str, aim: tuple[int, int, int]) -> None:
        boss.phase, boss.until, boss.aim = phase, self.step_count + BOSS_PHASES[phase], aim
        self._event("boss", phase=phase)

    def _slither(self, boss: Boss, head: Mob, body: list[Mob], aim: tuple[int, int, int]) -> None:
        """The head moves one block towards the aim, eating what is in its way. The body follows its trail."""
        gaps = (aim[0] - head.x, aim[1] - head.y, aim[2] - head.z)
        axis = max(range(3), key=lambda a: abs(gaps[a]))
        if gaps[axis] == 0:
            return
        spot = [head.x, head.y, head.z]
        spot[axis] += 1 if gaps[axis] > 0 else -1
        x = min(SX - 2, max(1, spot[0]))
        y = min(SEAL_LOW - 2, max(2, spot[1]))
        z = min(SZ - 2, max(1, spot[2]))
        if axis != 1:
            head.yaw = (90 if gaps[0] > 0 else 270) if axis == 0 else (180 if gaps[2] > 0 else 0)
        if any((q.x, q.z) == (x, z) and q.y <= y <= q.y + 1 for q in self.players):
            return
        i = x + ROW * z + LAYER * y
        if BLOCKS[self.blocks[i]].hardness:
            self._set(i, AIR)
        boss.trail = [(x, y, z), *boss.trail[: len(body) - 1]]
        for m, (mx, my, mz) in zip(body, boss.trail, strict=False):
            if m is not head and (mx, mz) != (m.x, m.z):
                m.yaw = (90 if mx > m.x else 270) if mx != m.x else (180 if mz > m.z else 0)
            m.x, m.y, m.z = mx, my, mz

    def _wound_boss(self, p: Player, m: Mob, damage: int) -> None:
        """Only iron bites. The head takes full damage, twice that when stunned, and the body a third."""
        boss = self.boss
        if boss is None:
            raise RuntimeError("the worm has a body but no mind")
        head = next(b for b in self.mobs if b.kind == "gnaw")
        if damage < WEAPONS["iron_sword"]:
            self.message = "the blade slides off its shell: this needs iron"
            return
        if self.together and all(q.gripped < self.step_count - 1 for q in self.players if q is not p):
            self.message = "its shell is closed: a partner must hold the heartroot"
            return
        if self.together:
            damage *= 2  # the open shell bares the flesh
        if m is not head:
            damage //= 3
        elif boss.phase == "stunned":
            damage *= 2
        head.health -= damage
        self._event("boss", phase="wounded")
        if head.health > 0:
            return
        self.boss = None
        self.mobs = [b for b in self.mobs if b.kind not in {"gnaw", "gnaw_segment", "rootling"}]
        self._event("kill", mob="gnaw")
        self._latch("boss_down")
        near = min(self.players, key=lambda q: abs(q.x - head.x) + abs(q.z - head.z))
        self._give(near, "heartseed", 1)

    # --- The ending -------------------------------------------------------------------------------------

    def _grow(self) -> None:
        """Adds one ring of the great tree each step. The win is the last one."""
        x, y, z = self.world.sapling
        for m in self.mobs:
            m.act = "idle"
        taken = {(p.x, p.y + up, p.z) for p in self.players for up in (0, 1)}
        for (dx, dy, dz), block in _TREE[self.growth - 1]:
            spot = (x + dx, y + dy, z + dz)
            if not self._inside(spot) or spot in taken:
                continue
            i = spot[0] + ROW * spot[2] + LAYER * spot[1]
            if block != ID["heartwood"] and self.blocks[i] != AIR:
                continue
            self._set(i, block)
        # The blight gives way to grass and flowers, in a circle that widens.
        blight, grass = ID["blight"], ID["grass"]
        r = self.growth * 13 // GROW_STEPS
        for cz in range(max(0, z - r), min(SZ, z + r + 1)):
            for cx in range(max(0, x - r), min(SX, x + r + 1)):
                if (cx - x) ** 2 + (cz - z) ** 2 > r * r:
                    continue
                i = cx + ROW * cz + LAYER * self.world.heights[cx + ROW * cz]
                if self.blocks[i] == blight:
                    self._set(i, grass)
                    if self.blocks[i + LAYER] == AIR and self.rng.below(2):
                        self._set(
                            i + LAYER, ID[("flower_red", "flower_blue", "tall_grass")[self.rng.below(3)]]
                        )
        self.growth += 1
        if self.growth > GROW_STEPS:
            self._latch("bloom")
            self.status = "won"


def _tree_rings() -> tuple[tuple[tuple[tuple[int, int, int], int], ...], ...]:
    """The great tree, cut into one group of blocks for every step of its growth."""
    wood, blossom = ID["heartwood"], ID["blossom"]
    found: dict[tuple[int, int, int], tuple[int, int]] = {}
    tall = 13
    for dy in range(tall):
        wide = 1 if dy < tall - 4 else 0
        for dz in range(-wide, wide + 1):
            for dx in range(-wide, wide + 1):
                if dy < 2 or not (dx and dz) or dy > tall - 3:
                    found[dx, dy, dz] = (1 + dy * 2, wood)
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        for out in range(1, 6 if dx and dz else 7):
            found[dx * out, 8 + out // 2, dz * out] = (18 + 2 * out, wood)
    for dy in range(6, 19):
        for dz in range(-9, 10):
            for dx in range(-9, 10):
                far = dx * dx + dz * dz + (2 * (dy - 11)) ** 2 * (1.6 if dy < 11 else 0.45)
                ragged = (dx * 7 + dy * 13 + dz * 5) % 11
                if far + ragged * 2 <= 78 and (dx, dy, dz) not in found:
                    when = 26 + int((dx * dx + dz * dz + (dy - 9) ** 2) ** 0.5 * 3)
                    found[dx, dy, dz] = (min(GROW_STEPS, when), blossom)
    rings: list[list[tuple[tuple[int, int, int], int]]] = [[] for _ in range(GROW_STEPS)]
    for spot in sorted(found, key=lambda s: (s[1], s[2], s[0])):
        when, block = found[spot]
        rings[when - 1].append((spot, block))
    return tuple(tuple(r) for r in rings)


_TREE = _tree_rings()
_COIL = ((2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (-1, 2), (-2, 2), (-2, 1), (-2, 0))
_RING = ((6, 0), (4, 4), (0, 6), (-4, 4), (-6, 0), (-4, -4), (0, -6), (4, -4))
_PLAYER_NUMBERS = (
    "x", "y", "z", "yaw", "pitch", "health", "food", "held", "act", "fallen", "ready", "target", "progress",
)  # fmt: skip
_TOGETHER_FIELDS = ("strain", "slipped", "gripped", "grip", "said")
_DO: dict[str, Callable[[Game, Player, JsonObject], bool]] = {
    "move": Game._move,
    "mine": Game._mine,
    "place": Game._place,
    "craft": Game._craft,
    "attack": Game._attack,
    "eat": Game._eat,
    "plant": Game._plant,
    "wait": Game._wait,
    "hold": Game._hold,
}

__all__ = ["ACTIONS", "DIRECTIONS", "KINDS", "PALETTE", "TOGETHER_ACTIONS", "Game", "Player"]
