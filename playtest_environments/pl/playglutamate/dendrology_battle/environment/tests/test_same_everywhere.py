"""Every frame of two whole battles, against hashes recorded on arm64. CI repeats them on amd64.

After a change to the ROM, record them again with this folder's parent and the repository root on PYTHONPATH:
`python tests/test_same_everywhere.py`.
"""

import hashlib
import json
from pathlib import Path

import pytest
from dendrology_battle.__main__ import parse_moves
from dendrology_battle.env import DendrologyBattle

from interfaces.environment import Status

RECORDED = Path(__file__).parent / "same_everywhere.json"
# Every button and every choice, then the first move until somebody wins.
BATTLES = {
    "solo": (False, "LRAUDLRSBBLA" + "BRADDA" * 4 + "BRAA" * 60),
    "versus": (True, "AA12AS5A45LA3" + "AA1" * 100),
}


def hashes(versus, moves):
    game = DendrologyBattle(versus=versus)
    frames, states = hashlib.sha256(), hashlib.sha256()
    count = 0

    def record(emulator):
        nonlocal count
        count += 1
        frames.update(emulator.picture() + emulator.sound())

    game.on_frame = record
    game.reset()
    for action in parse_moves(moves):
        if game.status() is Status.PLAYING:
            game.step(action)
            states.update(game.state_hash().encode())
    assert game.status() is not Status.PLAYING
    return {
        "rom": game.rom_hash,
        "frames": count,
        "pictures_and_sound": frames.hexdigest(),
        "states": states.hexdigest(),
    }


@pytest.mark.parametrize("name", BATTLES)
def test_every_frame_is_as_recorded(name):
    assert hashes(*BATTLES[name]) == json.loads(RECORDED.read_text(encoding="utf-8"))[name]


if __name__ == "__main__":
    recorded = {name: hashes(*battle) for name, battle in BATTLES.items()}
    RECORDED.write_text(json.dumps(recorded, indent=2) + "\n", encoding="utf-8")
