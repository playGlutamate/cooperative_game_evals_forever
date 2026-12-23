"""What the screen shows, as data. Pure functions of the state block, without its seed or random state.

Names are the ones on screen. Nothing here explains a rule: that is for the player to work out.
"""

from __future__ import annotations

from enum import IntEnum
from typing import NamedTuple

from interfaces.environment import Status
from interfaces.serialization import JsonObject

PINE, GINKGO = 0, 1
MAX_SAP = 5

_VERSUS, _STAGE, _RESULT = 0x05, 0x06, 0x07
_PHASE, _CURSOR, _TURN, _STAGES = 0x0C, 0x0D, 0x0F, 0x14
_SAP, _INTENT, _ANNOUNCED = 0x1C, 0x1E, 0x1F
_PARTY = (0x20, 0x90)
_LOSS = {GINKGO: 0x100, PINE: 0x102}
_ROOTED = 0x104
_AWAITS_GINKGO = 0x106
_OVER = 2


class Phase(IntEnum):
    NONE = 0
    BUSY = 1
    COMMAND = 2
    MOVES = 3
    PARTY = 4
    REPLACE = 5
    OVER = 6


MENUS = {Phase.COMMAND: "commands", Phase.MOVES: "moves"}
COMMANDS = {0: "MOVE", 1: "POT", 2: "SWAP", 3: "FLEE", 4: "ROOT"}
INTENTS = {1: "HIT", 2: "BIG HIT", 3: "ROOT", 4: "TRICK"}
STATUSES = {0: None, 1: "blight", 2: "dormant"}
NAMES = {3: "Eastern white pine", 4: "Ginkgo"}


class Move(NamedTuple):
    name: str
    sap: int


MOVES = {
    2: Move("Scrape", 0),
    7: Move("Pine Needle", 1),
    8: Move("Pinecone", 2),
    9: Move("Pine Sap", 1),
    16: Move("Fan Leaf", 1),
    17: Move("Stinky Seed", 1),
    18: Move("Gold Leaves", 3),
}


def phase(block: bytes) -> int:
    return block[_PHASE]


def is_over(block: bytes) -> bool:
    return block[_STAGE] == _OVER


def awaits_ginkgo(block: bytes) -> bool:
    """Versus only: the ROM still needs the ginkgo's choice. The pine must not be told."""
    return block[_AWAITS_GINKGO] == 1


def players_to_act(block: bytes) -> tuple[int, ...]:
    """Whose input the ROM waits for: in versus both at first, then whoever has not chosen yet."""
    pine = (PINE,) if phase(block) in MENUS else ()
    return (*pine, GINKGO) if awaits_ginkgo(block) else pine


def status(block: bytes) -> Status:
    """From the pine's side: `won` means the pine won, `lost` means the ginkgo did."""
    if not is_over(block):
        return Status.PLAYING
    return Status.WON if block[_RESULT] == 0 else Status.LOST


def game_view(block: bytes) -> JsonObject:
    """The whole screen, as the one person at the console sees it."""
    view = _public(block)
    view["menu"] = _menu(block)
    view["moves"] = _moves(block, PINE)
    view["pine"] |= {"root_ready": _root_ready(block, PINE), "projected_loss": _u16(block, _LOSS[PINE])}
    view["ginkgo"]["projected_loss"] = _u16(block, _LOSS[GINKGO])
    if not block[_VERSUS]:
        view["ginkgo"]["announces"] = _announcement(block)
    return view


def versus_view(block: bytes, player: int) -> JsonObject:
    """What one side may know. It never says what the other is pointing at, or whether they have chosen."""
    if player not in (PINE, GINKGO):
        raise ValueError(f"no player {player}")
    own, side = ("pine", PINE) if player == PINE else ("ginkgo", GINKGO)
    view = _public(block)
    view["you_are"] = own
    view["moves"] = _moves(block, side)
    view[own]["root_ready"] = _root_ready(block, side)
    if player == PINE:
        view["menu"] = _menu(block)
        view["ginkgo"]["projected_loss"] = _u16(block, _LOSS[GINKGO])
    else:
        view["your_choice_is_needed"] = awaits_ginkgo(block)
    return view


def _public(block: bytes) -> JsonObject:
    return {
        "status": status(block).value,
        "turn": block[_TURN],
        "pine": _tree(block, PINE),
        "ginkgo": _tree(block, GINKGO),
    }


def _tree(block: bytes, side: int) -> JsonObject:
    tree = block[_PARTY[side] :]
    stages = block[_STAGES + 3 * side :][:3]
    return {
        "name": NAMES.get(tree[0], "?"),
        "level": tree[1],
        "vigor": _u16(tree, 2),
        "max_vigor": _u16(tree, 4),
        "sap": block[_SAP + side],
        "max_sap": MAX_SAP,
        "status": STATUSES.get(tree[16] & 7),
        "stages": {
            name: value - 256 if value > 127 else value
            for name, value in zip(("might", "guard", "pace"), stages, strict=True)
        },
    }


def _moves(block: bytes, side: int) -> list[JsonObject]:
    moves = [MOVES.get(number, Move("?", 0)) for number in block[_PARTY[side] + 8 :][:4] if number]
    return [
        {"slot": slot, "name": move.name, "sap_cost": move.sap, "enough_sap": move.sap <= block[_SAP + side]}
        for slot, move in enumerate(moves, 1)
    ]


def _menu(block: bytes) -> JsonObject | None:
    if (name := MENUS.get(Phase(phase(block)))) is None:
        return None
    cursor = block[_CURSOR]
    if name == "commands":
        return {"name": name, "cursor": COMMANDS.get(cursor, "?")}
    return {"name": name, "cursor": _moves(block, PINE)[cursor]["name"]}


def _announcement(block: bytes) -> JsonObject | None:
    """The bubble over the foe's head, and the move that the text line names."""
    if (kind := INTENTS.get(block[_INTENT])) is None or Phase(phase(block)) not in MENUS:
        return None
    move = MOVES.get(block[_ANNOUNCED])
    return {"kind": kind, "move": move.name if move else None}


def _root_ready(block: bytes, side: int) -> bool:
    return block[_ROOTED + side] == 0


def _u16(data: bytes, at: int) -> int:
    return data[at] | data[at + 1] << 8
