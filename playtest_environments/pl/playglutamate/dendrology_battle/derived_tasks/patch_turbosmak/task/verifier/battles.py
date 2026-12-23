"""Which battles are played. The original ROM is played first, and what was pressed there is repeated."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from dendrology_battle import view
from dendrology_battle.cartridge import BLOCK_SIZE, STATE_ADDRESS
from dendrology_battle.env import DendrologyBattle
from record import Policy, Step, play

ROOT = 5
BASIC = 1
SCRAPE, STINKY_SEED = 1, 3

type Turn = Callable[[DendrologyBattle, random.Random], int]
"""What the pine does this turn: a move slot, 1 to 4, or ROOT."""


def block_of(game: DendrologyBattle) -> bytes:
    return game._cartridge.emulator.read(STATE_ADDRESS, BLOCK_SIZE)


def _possible(game: DendrologyBattle, side: int) -> list[int]:
    """Everything except the basic move. There is always something: each turn brings a drop of sap."""
    seen = game.player_view(side) if game.versus else game.view()
    moves = [m["slot"] for m in seen["moves"] if m["enough_sap"] and m["slot"] != BASIC]
    own = seen["pine" if side == view.PINE else "ginkgo"]
    return moves + [ROOT] * bool(own["root_ready"])


def other_moves(game: DendrologyBattle, dice: random.Random) -> int:
    return dice.choice(_possible(game, view.PINE))


def careful(game: DendrologyBattle, dice: random.Random) -> int:
    """Roots for the big hits and saves for the dearest move, so that the pine wins now and then."""
    seen, able = game.view(), _possible(game, view.PINE)
    big = (seen["ginkgo"].get("announces") or {}).get("kind") == "BIG HIT"
    if big and ROOT in able:
        return ROOT
    return next(slot for slot in (3, 2, 4, ROOT) if slot in able)


def basic_on_turn(turn: int, before: Turn = other_moves) -> Turn:
    return lambda game, dice: BASIC if game.view()["turn"] >= turn - 1 else before(game, dice)


def basic_when_it_roots(after: int) -> Turn:
    def choose(game: DendrologyBattle, dice: random.Random) -> int:
        seen = game.view()
        rooting = (seen["ginkgo"].get("announces") or {}).get("kind") == "ROOT"
        return BASIC if rooting and seen["turn"] >= after else other_moves(game, dice)

    return choose


def basic_too_late(game: DendrologyBattle, dice: random.Random) -> int:
    """When the Ginkgo is quicker and its blow must fell the pine. The marked loss is the highest roll."""
    pine = game.view()["pine"]
    return BASIC if pine["projected_loss"] * 0.85 >= pine["vigor"] else other_moves(game, dice)


@dataclass(frozen=True, slots=True)
class Battle:
    seed: int
    pine: Turn
    ginkgo: str = ""
    """Versus if there is anything here: its choices in order. The last one is repeated."""
    curious: bool = False
    """Also looks around in the menus."""

    @property
    def versus(self) -> bool:
        return bool(self.ginkgo)

    def record(self, rom: Path) -> list[Step]:
        return list(play(rom, self.seed, self._policy(), versus=self.versus))

    def _policy(self) -> Policy:
        dice = random.Random(self.seed)
        queue: list[str] = []

        def answer(game: DendrologyBattle) -> str:
            wanted = self.ginkgo[min(game.view()["turn"], len(self.ginkgo) - 1)]
            able = _possible(game, view.GINKGO)
            return wanted if wanted == str(SCRAPE) or int(wanted) in able else str(SCRAPE)

        def policy(game: DendrologyBattle) -> str | None:
            if not queue:
                waiting = game.players_to_act()
                if view.PINE in waiting:
                    slot = self.pine(game, dice)
                    queue.extend(self._look_around(dice))
                    queue.extend("LA" if slot == ROOT else "A" + "D" * (slot - 1) + "A")
                if view.GINKGO in waiting:
                    queue.insert(dice.choice((0, len(queue))), answer(game))
            return queue.pop(0)

        return policy

    def _look_around(self, dice: random.Random) -> str:
        # Never SELECT on the first move: what it says about TURBOSMAK is up to the author of the patch.
        return (
            dice.choice(("", "ADSBB", "ADDSBB", "ADRSBUB", "LRR", "AUB", "ADDDDSAB")) if self.curious else ""
        )


# Battles without the pine's basic move.
SOLO = [
    *(Battle(seed, other_moves, curious=True) for seed in (0, 11, 2024)),
    *(Battle(seed, careful) for seed in (0, 5, 77, 4096)),
]
VERSUS = [
    Battle(3, other_moves, "1", curious=True),
    Battle(8, other_moves, "1"),
    Battle(21, other_moves, "213141511"),
    Battle(34, other_moves, "2412341"),
]

# The basic move is chosen, but the pine falls before its turn comes.
TOO_LATE = [Battle(seed, basic_too_late) for seed in (14, 15)]

# Battles that end with it. The name says what is special about that turn.
KNOCK_OUTS: dict[str, list[Battle]] = {
    "ko_first_turn": [Battle(seed, basic_on_turn(1)) for seed in (0, 99, 123, 555)],
    "ko_later": [
        *(Battle(seed, basic_on_turn(turn)) for seed, turn in ((7, 2), (0, 4), (123, 6))),
        *(Battle(seed, basic_on_turn(turn, careful)) for seed, turn in ((0, 9), (55, 12))),
    ],
    "ko_rooted": [
        *(Battle(seed, basic_when_it_roots(after)) for seed, after in ((2, 0), (6, 2), (13, 4))),
        *(Battle(seed, basic_on_turn(1), "5") for seed in (4, 400)),
        # Stinky Seed may cut the pine's Might, so this is the weakest blow there is.
        Battle(16, basic_on_turn(5), "33335"),
    ],
    "ko_weakened": [
        Battle(17, basic_on_turn(6), "333331"),
        Battle(18, basic_on_turn(5), "33332"),
    ],
}
