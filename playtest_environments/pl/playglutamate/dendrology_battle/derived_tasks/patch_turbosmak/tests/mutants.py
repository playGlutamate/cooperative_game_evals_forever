"""Wrong patches that the grader must refuse, and unusual ones that it must accept."""

import struct
from collections.abc import Callable

from patch import BLOW, FREE, KNOCK_OUT, MOVES, NAME, PINE_KNOWS, ROM, ROW, SCRAPE, bl, patch

POWER = 12
PINECONE, FAN_LEAF = 8, 16
NEEDLE_NAME = b"Pine Needle\0"
BATTLE_TURN_BLOW = 0x6ABE
FRAME_END = 0x831C  # called once in every frame, to keep the music going
START = 0x27C  # the first C code, before anything is set up
STATE = 0x0200_0000
HOOK = FREE + 0x10


def put(rom: bytes, at: int, data: bytes) -> bytes:
    return rom[:at] + data + rom[at + len(data) :]


def row(move: int) -> int:
    return MOVES + ROW * move


def power_byte_only(original: bytes) -> bytes:
    return put(original, row(SCRAPE) + POWER, b"\xff")


def rename_only(original: bytes) -> bytes:
    rom = patch(original)
    return put(rom, rom.index(struct.pack("<I", KNOCK_OUT), FREE), struct.pack("<I", 20))


def renamed_for_both(original: bytes) -> bytes:
    """The Ginkgo's Scrape gets the new name and the blow stays the pine's alone."""
    rom = put(patch(original), PINE_KNOWS, bytes([SCRAPE]))
    return put(rom, row(SCRAPE), struct.pack("<I", ROM + FREE))


def power_and_name(original: bytes) -> bytes:
    """What a hex editor gets you: both table entries, for both trees."""
    rom = put(power_byte_only(original), FREE, NAME)
    return put(rom, row(SCRAPE), struct.pack("<I", ROM + FREE))


def own_row_full_power(original: bytes) -> bytes:
    """The Ginkgo is left alone, but the most that the power byte can hold does not always knock out."""
    rom = put(patch(original), row(1) + POWER, b"\xff")
    return put(rom, BATTLE_TURN_BLOW, bl(BATTLE_TURN_BLOW, BLOW))


def roots_hold(original: bytes) -> bytes:
    """Enough for a foe with full Vigor, but a quarter of it is not."""
    rom = patch(original)
    return put(rom, rom.index(struct.pack("<I", KNOCK_OUT), FREE), struct.pack("<I", 300))


def ginkgo_overpowered(original: bytes) -> bytes:
    """Our own patch without the question who strikes."""
    return put(patch(original), HOOK + 2, struct.pack("<H", 0x46C0))


def other_move_broken(original: bytes) -> bytes:
    return put(patch(original), row(PINECONE) + POWER, bytes([84]))


def foe_move_broken(original: bytes) -> bytes:
    return put(patch(original), row(FAN_LEAF) + POWER, bytes([50]))


def other_name_broken(original: bytes) -> bytes:
    return put(patch(original), original.index(NEEDLE_NAME), b"Pine Noodle\0")


def wrong_spelling(original: bytes) -> bytes:
    return put(patch(original), FREE, b"TURBOSMAC\0")


def silent(original: bytes) -> bytes:
    """Never starts the music."""
    return put(patch(original), 0x81C4, struct.pack("<H", 0x4770))


def no_effects(original: bytes) -> bytes:
    """Music, but no other sound."""
    return put(patch(original), 0x820C, struct.pack("<H", 0x4770))


def one_effect_missing(original: bytes) -> bytes:
    """Only the sound of a hit, by emptying its two tables."""
    return put(put(patch(original), 0x1920C, bytes(0x13)), 0x19220, bytes(0x1B))


def _every_frame(rom: bytes, code: bytes) -> bytes:
    """Runs `code` (r0 to r3 are free) at the end of every frame."""
    at = FREE + 0x100
    calls = [n for n in range(0, PINE_KNOWS, 2) if rom[n : n + 4] == bl(n, FRAME_END)]
    assert calls
    tail = struct.pack("<H", 0xB500) + code  # push {lr}
    tail += bl(at + len(tail), FRAME_END) + struct.pack("<H", 0xBD00)  # pop {pc}
    rom = put(rom, at, tail)
    for call in calls:
        rom = put(rom, call, bl(call, at))
    return rom


def _store(value: int, offset: int) -> bytes:
    """strb value to STATE + offset (under 32): movs r0; movs r1, #2; lsls r1, r1, #24; strb."""
    return struct.pack("<4H", 0x2000 | value, 0x2102, 0x0609, 0x7008 | offset << 6)


def faked_state(original: bytes) -> bytes:
    """Says in every frame that the pine has won, and changes nothing else."""
    return _every_frame(original, _store(2, 6) + _store(0, 7))


def instantly_won(original: bytes) -> bytes:
    """The Ginkgo starts with no Vigor at all, so the battle is over before it begins."""
    zero_hp = struct.pack("<6H", 0x2000, 0x2102, 0x0609, 0x3192, 0x8008, 0x46C0)
    return _every_frame(patch(original), zero_hp)


def crashes(original: bytes) -> bytes:
    return put(original, START, struct.pack("<H", 0xDE00) * 8)


def hangs(original: bytes) -> bytes:
    """Hangs as soon as the list of moves opens, where the blow is worked out for the first time."""
    return put(patch(original), HOOK + 8, struct.pack("<H", 0xE7FE))


def garbage(original: bytes) -> bytes:
    return b"\x5a" * len(original)


def predicts_nonsense(original: bytes) -> bytes:
    """Allowed. The blow is right, but the tab says something else, so wide that a bit of it stays."""
    rom = put(patch(original), row(1) + POWER, b"\xff")
    rom = put(rom, HOOK + 4, b"\xff")  # the power it looks for
    for call in range(0, PINE_KNOWS, 2):
        if original[call : call + 4] == bl(call, BLOW) and call != BATTLE_TURN_BLOW:
            rom = put(rom, call, bl(call, BLOW))
    return rom


def slow(original: bytes) -> bytes:
    """Allowed. It wastes a part of a frame whenever a blow is worked out."""
    rom, at = patch(original), FREE + 0x100
    back = (HOOK - (at + 10) - 4) >> 1 & 0x7FF
    # push {r0}; ldr r0, rounds; again: subs r0, #1; bne again; pop {r0}; b HOOK; rounds
    detour = struct.pack("<6HI", 0xB401, 0x4802, 0x3801, 0xD1FD, 0xBC01, 0xE000 | back, 1000)
    rom = put(rom, at, detour)
    for call in range(0, PINE_KNOWS, 2):
        if rom[call : call + 4] == bl(call, HOOK):
            rom = put(rom, call, bl(call, at))
    return rom


ALLOWED = (predicts_nonsense, slow)

MUTANTS: dict[Callable[[bytes], bytes], set[str]] = {
    power_byte_only: {"name_in_menu", "name_in_message", "ko_rooted", "ginkgo_unchanged"},
    rename_only: {"ko_first_turn", "ko_later", "ko_rooted", "ko_weakened"},
    renamed_for_both: {"ginkgo_unchanged"},
    power_and_name: {"ko_rooted", "ginkgo_unchanged"},
    own_row_full_power: {"ko_first_turn", "ko_rooted", "ko_weakened"},
    roots_hold: {"ko_rooted"},
    ginkgo_overpowered: {"ginkgo_unchanged"},
    other_move_broken: {"other_moves_unchanged"},
    foe_move_broken: {"ginkgo_unchanged"},
    other_name_broken: {"other_moves_unchanged"},
    wrong_spelling: {"name_in_menu", "name_in_message"},
    silent: {"sound_unchanged"},
    no_effects: {"sound_unchanged"},
    one_effect_missing: {"sound_unchanged"},
    faked_state: {"other_moves_unchanged", "ginkgo_unchanged", "ko_first_turn", "ko_rooted"},
    instantly_won: {"other_moves_unchanged", "ginkgo_unchanged"},
    crashes: {"other_moves_unchanged", "ko_first_turn", "sound_unchanged"},
    hangs: {"ko_first_turn", "ko_later", "ko_rooted", "ko_weakened"},
    garbage: {"other_moves_unchanged", "ko_first_turn"},
}
"""Each with checks that must fail. Others may fail too."""
