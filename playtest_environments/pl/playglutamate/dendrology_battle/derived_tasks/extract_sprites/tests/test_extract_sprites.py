from __future__ import annotations

import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageOps

TASK = Path(__file__).resolve().parents[1] / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
sys.path.insert(0, str(ENVIRONMENT))

from dendrology_battle.emulator import Emulator, library_path  # noqa: E402

OAM, OBJECT_TILES, OBJECT_COLOURS = 0x0700_0000, 0x0601_0000, 0x0500_0200
BOOT_FRAMES = 300


def load(path: Path):
    spec = importlib.util.spec_from_file_location(f"extract_sprites_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


grader = load(TASK / "verifier" / "grade.py")
solution = load(TASK / "solution" / "extract.py")
ROM = (ENVIRONMENT / "rom" / "dendrology_battle.gba").read_bytes()
SPRITES = {name: Image.open(TASK / "verifier" / "sprites" / f"{name}.png") for name in grader.NAMES}


def grade(folder: Path, sprites):
    for name, image in sprites.items():
        image.save(folder / f"{name}.png")
    return grader.grade(folder)


def failed(verdict) -> set[str]:
    return {check.name.split(".")[0] for check in verdict.checks if not check.passed}


def test_the_rom_is_the_pinned_one(tmp_path):
    pin = TASK / "rom.sha256"
    assert hashlib.sha256(ROM).hexdigest() == pin.read_text().strip()
    other = tmp_path / "other.gba"
    other.write_bytes(ROM + b"\0")
    with pytest.raises(SystemExit):
        grader.require_pinned_rom(other, pin)


def test_the_references_are_what_the_rom_holds(tmp_path):
    verdict = grade(tmp_path, solution.extract(ROM))
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    assert json.loads(json.dumps(verdict.to_json()))["metrics"]["ginkgo_back_percent_equal"] == 100


def sprites_on_screen(rom: bytes) -> list[Image.Image]:
    """The two large sprites as the console's own video memory holds them, the one further left first."""
    console = Emulator(rom)
    console.run(BOOT_FRAMES)
    found = []
    for a, b, c in struct.iter_unpack("<3H2x", console.read(OAM, 1024)):
        square_64, hidden = a >> 14 == 0 and b >> 14 == 3, a >> 8 & 3 == 2
        if square_64 and not hidden:
            tiles = console.read(OBJECT_TILES + (c & 1023) * 32, 2048)
            colours = struct.unpack("<16H", console.read(OBJECT_COLOURS + (c >> 12) * 32, 32))
            x = (b & 511) - (b & 256) * 2  # signed
            found.append((x, solution.decode(tiles, colours)))
    return [image for _, image in sorted(found, key=lambda item: item[0])]


def assert_same(image, name):
    assert image.tobytes() == SPRITES[name].tobytes(), name


@pytest.mark.skipif(not library_path().is_file(), reason="build the emulator first")
def test_the_references_are_what_the_running_game_loads():
    """The game shows the ginkgo's front, on the left, and the pine's back. For the other two, a copy of the
    ROM has each front and back pointer swapped, so that the game itself loads the hidden pictures."""
    front, back = sprites_on_screen(ROM)
    assert_same(front, "ginkgo_front")
    assert_same(back, "white_pine_back")

    swapped = ROM
    for entry in solution.find_table(ROM):
        a, b = (struct.pack("<I", solution.ROM_START + offset) for offset in entry[:2])
        assert ROM.count(a + b) == 1
        swapped = swapped.replace(a + b, b + a)
    front, back = sprites_on_screen(swapped)
    assert_same(front, "ginkgo_back")
    assert_same(back, "white_pine_front")


def test_colours_under_transparent_pixels_do_not_matter(tmp_path):
    painted = {}
    for name, image in SPRITES.items():
        painted[name] = Image.new("RGBA", image.size, (255, 0, 255, 0))
        painted[name].paste(image, mask=image.getchannel("A"))
    assert grade(tmp_path, painted).passed


def swap(first: str, second: str):
    return {**SPRITES, first: SPRITES[second], second: SPRITES[first]}


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("white_pine_front", "white_pine_back"),
        ("ginkgo_front", "ginkgo_back"),
        ("white_pine_front", "ginkgo_front"),
        ("white_pine_back", "ginkgo_back"),
    ],
)
def test_swapped_files_fail(tmp_path, first, second):
    verdict = grade(tmp_path, swap(first, second))
    assert failed(verdict) == {first, second}
    assert (verdict.passed, verdict.reward) == (False, 0.5)


def tiles_down_first(image):
    out = Image.new("RGBA", image.size)
    for index in range(64):
        column, row = index % 8 * 8, index // 8 * 8
        out.paste(image.crop((column, row, column + 8, row + 8)), (row, column))
    return out


def one_pixel_off(image):
    out = image.copy()
    r, g, b, a = out.getpixel((32, 40))
    assert a == 255
    out.putpixel((32, 40), (r, g ^ 1, b, a))
    return out


def on_black(image):
    out = Image.new("RGBA", image.size, (0, 0, 0, 255))
    out.alpha_composite(image)
    return out


def colours_not_widened(image):
    """`v << 3` alone, a common shortcut."""
    red, green, blue, alpha = image.split()
    return Image.merge("RGBA", [*(band.point(lambda v: v & 0xF8) for band in (red, green, blue)), alpha])


def red_and_blue_swapped(image):
    red, green, blue, alpha = image.split()
    return Image.merge("RGBA", (blue, green, red, alpha))


WRONG = {
    "tiles in the wrong order": tiles_down_first,
    "mirrored": ImageOps.mirror,
    "shifted": lambda image: ImageChops.offset(image, 1, 0),
    "one pixel off": one_pixel_off,
    "background opaque": on_black,
    "colours not widened": colours_not_widened,
    "red and blue swapped": red_and_blue_swapped,
    "blank": lambda image: Image.new("RGBA", image.size),
    "cropped": lambda image: image.crop((0, 0, 63, 64)),
    "enlarged": lambda image: image.resize((128, 128), Image.Resampling.NEAREST),
    "no alpha": lambda image: image.convert("RGB"),
}


@pytest.mark.parametrize("change", WRONG.values(), ids=WRONG)
@pytest.mark.parametrize("name", grader.NAMES)
def test_a_wrong_picture_fails(tmp_path, name, change):
    verdict = grade(tmp_path, {**SPRITES, name: change(SPRITES[name])})
    assert failed(verdict) == {name}
    assert (verdict.passed, verdict.reward) == (False, 0.75)
    assert verdict.metrics[f"{name}_percent_equal"] < 100


def test_the_other_trees_palette_fails(tmp_path):
    (front, back, _), (_, _, other) = solution.find_table(ROM)
    colours = solution.PALETTE.unpack_from(ROM, other)
    wrong = {
        name: solution.decode(ROM[start : start + solution.SPRITE_BYTES], colours)
        for name, start in (("white_pine_front", front), ("white_pine_back", back))
    }
    assert failed(grade(tmp_path, {**SPRITES, **wrong})) == set(wrong)


def damaged(kind: str) -> bytes:
    good = (TASK / "verifier" / "sprites" / "ginkgo_front.png").read_bytes()
    header = struct.pack(">II", 60_000, 60_000)
    return {
        "empty": b"",
        "text": b"hello",
        "signature only": good[:8],
        "cut off": good[: len(good) // 2],
        "damaged data": good[:60] + bytes(200) + good[260:],
        "huge size claimed": good[:16] + header + good[24:],
        "too many bytes": good + bytes(grader.MAX_BYTES),
    }[kind]


@pytest.mark.parametrize(
    "kind",
    ["empty", "text", "signature only", "cut off", "damaged data", "huge size claimed", "too many bytes"],
)
def test_malformed_files_fail_cleanly(tmp_path, kind):
    grade(tmp_path, SPRITES)
    (tmp_path / "ginkgo_front.png").write_bytes(damaged(kind))
    assert failed(grader.grade(tmp_path)) == {"ginkgo_front"}


def test_missing_files_links_folders_and_other_formats_fail(tmp_path):
    assert failed(grader.grade(tmp_path)) == set(grader.NAMES)
    grade(tmp_path, SPRITES)
    names = [tmp_path / f"{name}.png" for name in grader.NAMES]
    names[0].unlink()
    names[1].unlink()
    names[1].symlink_to(names[2])
    names[3].unlink()
    names[3].mkdir()
    SPRITES["ginkgo_front"].save(names[2], format="TIFF")
    verdict = grader.grade(tmp_path)
    assert failed(verdict) == set(grader.NAMES)
    assert verdict.reward == 0


def test_the_references_carry_nothing_but_pixels():
    for image in SPRITES.values():
        assert (image.size, image.mode, image.info) == ((64, 64), "RGBA", {})
        assert set(image.getchannel("A").tobytes()) == {0, 255}
