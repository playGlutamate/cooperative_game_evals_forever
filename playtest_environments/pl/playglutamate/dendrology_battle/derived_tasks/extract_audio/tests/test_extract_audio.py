from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import struct
import sys
import wave
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
ENVIRONMENT = TASK.parents[1] / "environment"
ROM = ENVIRONMENT / "rom" / "dendrology_battle.gba"


def load(path: Path):
    spec = importlib.util.spec_from_file_location(f"extract_audio_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


verify = load(TASK / "task" / "verifier" / "verify.py")
solution = load(TASK / "task" / "solution" / "render.py")
emulator = load(ENVIRONMENT / "dendrology_battle" / "emulator.py")
RIGHT = verify.REFERENCE.read_bytes()
SOUND = verify.parse_wav(RIGHT)


def wav(samples: bytes = SOUND, *, channels=1, width=1, rate=32_768) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(channels)
        file.setsampwidth(width)
        file.setframerate(rate)
        file.writeframes(samples)
    return out.getvalue()


def chunk(name: bytes, body: bytes) -> bytes:
    return name + struct.pack("<I", len(body)) + body + b"\0" * (len(body) % 2)


def riff(*chunks: bytes) -> bytes:
    body = b"WAVE" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


FMT = chunk(b"fmt ", struct.pack("<HHIIHH", *verify.FORMAT))
DATA = chunk(b"data", SOUND)


def grade(folder: Path, data: bytes):
    (folder / verify.NAME).write_bytes(data)
    return verify.grade(folder)


def test_everything_is_pinned_to_the_shipped_rom():
    found = hashlib.sha256(ROM.read_bytes()).hexdigest()
    assert (TASK / "task" / "rom.sha256").read_text().split() == [found, ROM.name]
    assert found == solution.ROM_SHA256


def test_the_reference_solution_is_exact(tmp_path):
    solution.main(str(ROM), str(tmp_path / verify.NAME))
    verdict = verify.grade(tmp_path)
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    assert verdict.metrics == {
        "samples_submitted": 32_768,
        "first_difference": None,
        "percent_equal": 100.0,
        "similarity": 1.0,
    }


@pytest.mark.skipif(
    not emulator.library_path().is_file() and not os.environ.get("CI"), reason="build the emulator first"
)
def test_the_running_game_plays_the_reference():
    """The game plays a buffer in rounds, so each stretch is still in memory just after it is heard."""
    console = emulator.Emulator(ROM.read_bytes())
    signed = bytes(sample ^ 0x80 for sample in SOUND)
    stretch, clocks_a_sample, clocks_a_frame = 4096, 512, 280_896
    start = 101_409  # the clock at which the first sample is handed over
    frame = 0
    for begin in range(0, len(signed), stretch):
        played = -(-(start + (begin + stretch) * clocks_a_sample) // clocks_a_frame)
        console.run(played - frame, draw=False)
        frame = played
        assert signed[begin : begin + stretch] in console.read(0x0200_0000, 0x4_0000), begin


@pytest.mark.parametrize(
    ("samples", "first"),
    [
        (SOUND[1:] + SOUND[-1:], None),
        (b"\x80" + SOUND[:-1], None),
        (SOUND[:20_000] + bytes([SOUND[20_000] ^ 1]) + SOUND[20_001:], 20_000),
        (SOUND[:-1] + bytes([SOUND[-1] ^ 1]), 32_767),
        (SOUND[:-1], 32_767),
        (SOUND + b"\x80", 32_768),
        (bytes(b ^ 0x80 for b in SOUND), 0),
        (b"", 0),
    ],
    ids=["early", "late", "one changed", "last changed", "short", "long", "signed", "empty"],
)
def test_nearly_right_is_wrong(tmp_path, samples, first):
    verdict = grade(tmp_path, wav(samples))
    assert (verdict.passed, verdict.reward) == (False, 0.0)
    assert verdict.metrics["samples_submitted"] == len(samples)
    if first is not None:
        assert verdict.metrics["first_difference"] == first


def test_silence_scores_nothing(tmp_path):
    verdict = grade(tmp_path, wav(b"\x80" * 32_768))
    assert not verdict.passed
    assert verdict.metrics["similarity"] == 0.0


def test_one_wrong_sample_is_reported_as_close(tmp_path):
    metrics = grade(tmp_path, wav(SOUND[:100] + b"\x90" + SOUND[101:])).metrics
    assert (metrics["first_difference"], metrics["percent_equal"]) == (100, 99.997)
    assert 0.9 < metrics["similarity"] < 1


@pytest.mark.parametrize(
    "data",
    [
        wav(rate=16_384),
        wav(rate=44_100),
        wav(channels=2),
        wav(width=2),
        b"",
        b"RIFF",
        SOUND,
        RIGHT[:-1],
        RIGHT + b"\0",
        RIGHT[:40],
        riff(),
        riff(FMT),
        riff(DATA),
        riff(DATA, FMT),
        riff(FMT, FMT, DATA),
        riff(FMT, DATA, DATA),
        riff(chunk(b"fmt ", b"\1\0"), DATA),
        riff(FMT, b"data\xff\xff\xff\xff" + SOUND),
        riff(FMT, DATA, b"LIS"),
        riff(FMT, chunk(b"LIST", b"\0" * verify.MAX_BYTES), DATA),
    ],
)
def test_other_files_fail_cleanly(tmp_path, data):
    verdict = grade(tmp_path, data)
    assert (verdict.passed, verdict.reward) == (False, 0.0)
    assert not verdict.checks[0].passed


def test_an_extra_chunk_is_allowed(tmp_path):
    assert grade(tmp_path, riff(FMT, chunk(b"LIST", b"odd"), DATA)).passed


def test_missing_files_links_and_folders_fail(tmp_path):
    assert not verify.grade(tmp_path).passed
    (tmp_path / verify.NAME).symlink_to(verify.REFERENCE)
    assert not verify.grade(tmp_path).passed
    (tmp_path / verify.NAME).unlink()
    (tmp_path / verify.NAME).mkdir()
    verify.main(tmp_path, tmp_path)
    assert json.loads((tmp_path / "verdict.json").read_text())["passed"] is False
