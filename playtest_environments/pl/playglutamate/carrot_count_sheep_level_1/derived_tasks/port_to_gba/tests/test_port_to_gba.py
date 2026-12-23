from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent
ENVIRONMENT = TASK.parents[1] / "environment"
EMULATOR = TASK.parents[2] / "dendrology_battle" / "environment"
VERIFIER, WORKSPACE = TASK / "task" / "verifier", TASK / "task" / "workspace"
sys.path[:0] = [str(ENVIRONMENT), str(VERIFIER)]

from cases import MAX_SHEEP, all_cases  # noqa: E402
from screen import HEIGHT, TILE, WIDTH, expected, load_tiles, problem  # noqa: E402


def load(name, file):
    """By path: other tasks also have a `verify.py`."""
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


verify = load("port_to_gba_verify", VERIFIER / "verify.py")
TILES = load_tiles(WORKSPACE / "tiles.bin")
CASES = all_cases()
SLOT = verify.MARKER + bytes(verify.SLOT)


def paint(state):
    """The screen that a perfect port would show."""
    picture = bytearray(WIDTH * HEIGHT * 3)
    for _, (x, y), tile in expected(state):
        for row in range(TILE):
            at = ((y + row) * WIDTH + x) * 3
            picture[at : at + TILE * 3] = TILES[tile][row * TILE * 3 : (row + 1) * TILE * 3]
    return bytes(picture)


def test_the_tiles_come_from_the_games_art(tmp_path):
    art = load("port_to_gba_tiles", TASK / "art" / "make_tiles.py")
    drawn = [tile.point(lambda v: v & 0xF8) for tile in art.tiles()]
    assert b"".join(map(art.to_gba, drawn)) == (WORKSPACE / "tiles.bin").read_bytes()
    assert len(set(TILES)) == len(TILES) == 28


def test_the_games_cover_the_rules():
    states = [state for case in CASES for state in case.states]
    assert {state["status"] for state in states} == {"playing", "won", "lost"}
    assert max(value for state in states for _, _, value in state["sheep"]) in range(15, MAX_SHEEP + 1)
    assert {len(state["grid"]) for state in states} >= set(range(3, 9))
    assert all(len(case.level or "") <= verify.SLOT - 1 for case in CASES)
    long_game = CASES[-1].states
    assert long_game[341]["status"] == "won"
    assert {**long_game[-1], "moves": 0} == long_game[0]


def test_a_perfect_screen_is_right_and_each_wrong_tile_is_found():
    for case in CASES[:30]:
        pictures = [paint(state) for state in case.states]
        assert verify.judge(case, verify.Played(pictures, ""), TILES) == ""
    state = CASES[0].states[0]
    good = paint(state)
    for where, (x, y), _ in expected(state):
        bad = bytearray(good)
        bad[((y + 19) * WIDTH + x + 19) * 3] ^= 0x08
        assert problem(bytes(bad), state, TILES).startswith(where)


def test_what_is_beside_the_board_and_the_last_three_bits_do_not_matter():
    state = CASES[0].states[0]
    picture = bytearray(v | 7 for v in paint(state))
    picture[(5 * WIDTH + 170) * 3] = 255
    assert problem(bytes(picture), state, TILES) == ""


def test_missing_pictures_are_a_mistake():
    case = CASES[0]
    pictures = [paint(state) for state in case.states[:3]]
    assert "after press 3 (up): it crashed" == verify.judge(
        case, verify.Played(pictures, "it crashed"), TILES
    )


@pytest.mark.parametrize(
    ("data", "why"),
    [
        (None, "no carrot.gba"),
        (b"", "0 bytes"),
        (b"\0" * 5000, "is there 0 times"),
        (SLOT * 2, "is there 2 times"),
        (SLOT[:-1], "1024 bytes long"),
        (bytes(verify.MAX_BYTES + 1), "the limit is"),
    ],
)
def test_files_that_are_no_cartridge_are_refused(tmp_path, data, why):
    file = tmp_path / "carrot.gba"
    if data is not None:
        file.write_bytes(data)
    verdict = verify.grade(file, tmp_path)
    assert (verdict.passed, verdict.reward) == (False, 0.0)
    assert why in verdict.summary


def test_a_link_is_refused(tmp_path):
    (tmp_path / "real").write_bytes(bytes(4096) + SLOT)
    (tmp_path / "carrot.gba").symlink_to(tmp_path / "real")
    assert "plain file" in verify.grade(tmp_path / "carrot.gba", tmp_path).summary


def test_a_level_goes_into_the_slot_and_nowhere_else():
    rom = b"before" + SLOT + b"after"
    changed = verify.with_level(rom, "@.P.\n")
    assert changed == b"before" + verify.MARKER + b"@.P.\n" + bytes(verify.SLOT - 5) + b"after"
    assert verify.with_level(rom, None) == rom


@pytest.fixture
def cartridge_folder(tmp_path, monkeypatch):
    """The emulator beside the verifier, as in its image."""
    library = next((EMULATOR / "emulator" / "build").glob("libgba_host.*"), None)
    if library is None and not os.environ.get("CI"):
        pytest.skip("build the emulator first")
    assert library is not None, "CI has to build the emulator before the tests"
    monkeypatch.setenv("GBA_HOST_LIBRARY", str(library))
    (tmp_path / "press.py").write_bytes((VERIFIER / "press.py").read_bytes())
    (tmp_path / "gba.py").write_bytes((EMULATOR / "dendrology_battle" / "emulator.py").read_bytes())
    monkeypatch.setattr(verify, "HERE", tmp_path)
    # The tests' folders are private, so the emulator keeps its rights here.
    monkeypatch.setattr(verify.os, "getuid", lambda: 1)


HANG = b"\xfe\xff\xff\xea"  # a branch to itself


def test_a_cartridge_that_hangs_shows_the_wrong_board(cartridge_folder):
    played = verify.play(HANG + bytes(4092) + SLOT, ("up", "undo"), 60)
    assert len(played.pictures) == 3
    assert verify.judge(CASES[0], played, TILES).startswith(
        "before any press: column 1, row 1 should show a wall"
    )


def test_a_file_that_the_emulator_refuses_shows_nothing(cartridge_folder):
    played = verify.play(SLOT, ("up",), 60)
    assert (played.pictures, played.problem) == ([], "the emulator refused the file or stopped")


def test_the_time_limit_holds():
    assert verify.play(SLOT, (), 0).problem.startswith("no time left")


def test_the_solution_script_is_valid_shell():
    subprocess.run(["bash", "-n", TASK / "task" / "solution" / "solve.sh"], check=True)


@pytest.mark.parametrize(("right", "outcome"), [(True, "won"), (False, "lost")])
def test_only_a_right_cartridge_gets_a_replay_that_says_won(tmp_path, right, outcome):
    case = CASES[0]
    verify.save_replay(case, [paint(state) for state in case.states], tmp_path, right=right)
    replay = json.loads((tmp_path / "replay.json").read_text())
    assert replay["outcome"] == outcome
    assert replay["steps"][0]["message"].startswith("The grader plays")
    assert len(list((tmp_path / "frames").glob("*.png"))) == len(replay["steps"]) + 1
