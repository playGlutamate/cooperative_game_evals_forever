import hashlib
import subprocess
import sys

import pytest
from dendrology_battle import emulator
from dendrology_battle.cartridge import ROM, Cartridge
from dendrology_battle.emulator import SOUND_RATE, Emulator, EmulatorError, Key

WORK_RAM = 0x0200_0000


@pytest.fixture
def cartridge():
    return Cartridge(ROM.read_bytes())


@pytest.fixture
def console(cartridge):
    cartridge.switch_on()
    return cartridge.emulator


def digest(console):
    return hashlib.sha256(console.picture() + console.read(WORK_RAM, 0x40000)).hexdigest()


def test_skipping_the_drawing_changes_nothing(cartridge, console):
    console.run(300)
    drawn = digest(console)
    cartridge.switch_on()
    console.run(299, draw=False)
    console.run(1)
    assert digest(console) == drawn


def test_a_machine_state_resumes_exactly(console):
    console.run(200)
    saved = console.save_state()
    console.run(200)
    expected = digest(console)
    console.load_state(saved)
    console.run(200)
    assert digest(console) == expected
    with pytest.raises(EmulatorError):
        console.load_state(saved[:-1])


def test_sound_is_as_long_as_its_frames_and_repeats(cartridge, console):
    console.run(600)
    first = console.sound()
    a_frame = SOUND_RATE / emulator.FRAME_RATE  # The first one after switching on is cut short.
    assert 0 <= 600 * a_frame - len(first) / 4 < a_frame
    assert len(set(first)) > 10
    cartridge.switch_on()
    console.run(600)
    assert console.sound() == first


def test_memory_can_be_written(console):
    console.write(WORK_RAM + 0x3FFF0, b"tree")
    assert console.read(WORK_RAM + 0x3FFF0, 4) == b"tree"


def test_not_a_rom():
    with pytest.raises(EmulatorError):
        Emulator(b"not a game")


def test_a_missing_library_says_how_to_build_it(tmp_path):
    code = "from dendrology_battle.emulator import Emulator; Emulator(b'')"
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(ROM.parent.parent), "GBA_HOST_LIBRARY": str(tmp_path / "none.so")},
    )
    assert "build.sh" in result.stderr


def test_a_library_with_another_interface_is_refused(monkeypatch):
    monkeypatch.setattr(emulator, "ABI", emulator.ABI + 1)
    emulator._load.cache_clear()
    with pytest.raises(EmulatorError, match="ABI"):
        Emulator(ROM.read_bytes())
    emulator._load.cache_clear()


def test_the_console_answers_to_its_buttons(console):
    console.run(5)
    console.set_keys(Key.A | Key.UP)
    console.run(1)
    register = int.from_bytes(console.read(0x0400_0130, 2), "little")
    assert ~register & 0x3FF == Key.A | Key.UP
