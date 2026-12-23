from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import struct
import sys
import zlib
from itertools import takewhile
from pathlib import Path

import pytest
from PIL import Image

TASK = Path(__file__).resolve().parents[1]


def load(path: Path):
    spec = importlib.util.spec_from_file_location(f"extract_first_frame_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


grader = load(TASK / "task" / "verifier" / "grade.py")
solution = load(TASK / "task" / "solution" / "draw_first_frame.py")
recorder = load(TASK / "reference" / "record.py")
ROM = recorder.ROM.read_bytes()
TRUTH = Image.open(grader.REFERENCE)
SIZE = TRUTH.size


def grade(folder: Path, picture: Image.Image | bytes):
    path = folder / grader.NAME
    if isinstance(picture, bytes):
        path.write_bytes(picture)
    else:
        picture.save(path, "PNG")
    return grader.grade(folder)


def recoloured(change) -> Image.Image:
    return Image.merge("RGB", [band.point(change) for band in TRUTH.split()])


def png(width: int, height: int, data: bytes, *extra: tuple[bytes, bytes]) -> bytes:
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    chunks = [(b"IHDR", header), *extra, (b"IDAT", data), (b"IEND", b"")]
    return b"\x89PNG\r\n\x1a\n" + b"".join(
        struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        for kind, body in chunks
    )


def test_the_rom_is_the_pinned_one(tmp_path):
    pin = TASK / "task" / "rom.sha256"
    assert hashlib.sha256(ROM).hexdigest() == pin.read_text().strip()
    (tmp_path / "other.gba").write_bytes(ROM + b"\0")
    with pytest.raises(SystemExit):
        grader.require_pinned_rom(tmp_path / "other.gba", pin)


def test_drawing_from_the_rom_gives_the_reference(tmp_path):
    verdict = grade(tmp_path, solution.draw(solution.Rom(ROM)))
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    assert json.loads(json.dumps(verdict.to_json()))["metrics"] == {"percent_equal": 100, "similarity": 1}


@pytest.mark.skipif(not recorder.EMULATOR_BUILT, reason="build the emulator first")
def test_the_emulator_shows_the_reference_as_the_prompt_says():
    frames = recorder.frames()
    before = list(takewhile(lambda frame: recorder.colours(frame) <= 2, frames))
    plain = {frame[i : i + 3] for frame in before for i in range(0, len(frame), 3)}
    assert plain <= {b"\0\0\0", b"\xff\xff\xff"}
    assert recorder.first_picture() == TRUTH.tobytes()
    # `takewhile` used up the first picture itself.
    assert all(next(frames) == TRUTH.tobytes() for _ in range(60))


def test_the_picture_is_worth_drawing_and_uses_the_stated_colours():
    assert TRUTH.mode == "RGB"
    assert len(TRUTH.getcolors(38_400)) > 30
    assert all(value == (value >> 3) << 3 | value >> 5 for value in set(TRUTH.tobytes()))


def test_one_wrong_pixel_fails(tmp_path):
    picture = TRUTH.copy()
    red, green, blue = picture.getpixel((239, 159))
    picture.putpixel((239, 159), (red, green, blue ^ 1))
    verdict = grade(tmp_path, picture)
    assert (verdict.passed, verdict.reward) == (False, 0)
    assert verdict.summary == "38399 of 38400 pixels are equal"
    assert verdict.metrics["percent_equal"] < 100


@pytest.mark.parametrize(
    "picture",
    [
        pytest.param(Image.merge("RGB", TRUTH.split()[::-1]), id="red and blue swapped"),
        pytest.param(recoloured(lambda v: v & 0xF8), id="low bits left at zero"),
        pytest.param(recoloured(lambda v: (v >> 3) * 255 // 31), id="scaled by 255/31"),
        pytest.param(Image.new("RGB", SIZE), id="black"),
        pytest.param(Image.new("RGB", SIZE, "white"), id="white"),
        pytest.param(TRUTH.transpose(Image.Transpose.FLIP_LEFT_RIGHT), id="mirrored"),
        pytest.param(TRUTH.convert("L"), id="grey"),
        pytest.param(png(*SIZE, zlib.compress(b"\0" * 721)), id="only one row"),
    ],
)
def test_wrong_pictures_fail(tmp_path, picture):
    verdict = grade(tmp_path, picture)
    assert (verdict.passed, verdict.reward) == (False, 0)
    assert verdict.metrics["percent_equal"] < 100


def test_other_colour_types_with_the_same_pixels_pass(tmp_path):
    for picture in (TRUTH.convert("RGBA"), TRUTH.quantize(256)):
        assert picture.convert("RGB").tobytes() == TRUTH.tobytes()
        assert grade(tmp_path, picture).passed


ROWS = zlib.compress(b"".join(b"\0" + bytes(720) for _ in range(160)))
BAD_FILES = {
    "empty": b"",
    "text": b"hello",
    "header only": b"\x89PNG\r\n\x1a\n",
    "no header": b"\x89PNG\r\n\x1a\n" + bytes(64),
    "cut short": grader.REFERENCE.read_bytes()[:900],
    "too many bytes": grader.REFERENCE.read_bytes() + bytes(grader.MAX_BYTES),
    "broken pixels": png(*SIZE, b"not zlib"),
    "claims a huge size": png(2**31 - 1, 2**31 - 1, ROWS),
    "over Pillow's limit": png(20_000, 20_000, ROWS),
    "text bomb": png(*SIZE, ROWS, (b"zTXt", b"a\0\0" + zlib.compress(bytes(100_000_000)))),
}


@pytest.mark.parametrize("data", BAD_FILES.values(), ids=BAD_FILES.keys())
def test_malformed_files_fail_cleanly(tmp_path, data):
    verdict = grade(tmp_path, data)
    assert (verdict.passed, verdict.reward, verdict.metrics["percent_equal"]) == (False, 0, 0)
    assert verdict.checks[0].detail


def test_wrong_kinds_of_picture_fail_cleanly(tmp_path):
    clear = TRUTH.convert("RGBA")
    clear.putpixel((0, 0), (*TRUTH.getpixel((0, 0)), 254))
    jpeg = io.BytesIO()
    TRUTH.save(jpeg, "JPEG")
    pictures = [
        TRUTH.crop((0, 0, 239, 160)),
        TRUTH.resize((480, 320), Image.Resampling.NEAREST),
        TRUTH.transpose(Image.Transpose.ROTATE_90),
        Image.new("I;16", SIZE),
        clear,
        jpeg.getvalue(),
    ]
    for picture in pictures:
        verdict = grade(tmp_path, picture)
        assert (verdict.passed, verdict.metrics["percent_equal"]) == (False, 0)


def test_missing_files_links_and_folders_fail_cleanly(tmp_path):
    assert not grader.grade(tmp_path).passed
    path = tmp_path / grader.NAME
    path.symlink_to(grader.REFERENCE)
    assert not grader.grade(tmp_path).passed
    path.unlink()
    path.mkdir()
    assert not grader.grade(tmp_path).passed
