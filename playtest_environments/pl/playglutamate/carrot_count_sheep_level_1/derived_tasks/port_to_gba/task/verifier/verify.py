"""Play the submitted cartridge beside the real game, and compare the screens tile by tile."""

from __future__ import annotations

import io
import json
import os
import random
import resource
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from carrot_count_sheep.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from cases import Case, all_cases
from PIL import Image
from screen import HEIGHT, PICTURE_BYTES, WIDTH, load_tiles, problem

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict

HERE = Path(__file__).resolve().parent
MARKER, SLOT = b"CARROT LEVEL ROM", 1024
MAX_BYTES = 1024 * 1024
CASE_SEC, TOTAL_SEC = 90.0, 300.0
MEMORY, OUTPUT = 512 * 1024 * 1024, 256 * 1024 * 1024
# The kernel counts processes per user across containers, so runs side by side need different users.
USER = random.SystemRandom().randrange(100_000, 2_000_000)


class Refused(ValueError):
    """There is no cartridge here to play."""


def fetch(source: Path) -> bytes:
    """A plain file only, so a link cannot point at anything of ours."""
    try:
        info = os.lstat(source)
    except OSError:
        raise Refused("there is no carrot.gba") from None
    if not stat.S_ISREG(info.st_mode):
        raise Refused("carrot.gba is not a plain file")
    if not 0 < info.st_size <= MAX_BYTES:
        raise Refused(f"carrot.gba has {info.st_size} bytes; the limit is {MAX_BYTES}")
    rom = source.read_bytes()
    if (found := rom.count(MARKER)) != 1:
        raise Refused(f"the text {MARKER.decode()!r} must be in the file once, and is there {found} times")
    if rom.index(MARKER) + len(MARKER) + SLOT > len(rom):
        raise Refused(f"the level slot must be {SLOT} bytes long")
    return rom


def with_level(rom: bytes, level: str | None) -> bytes:
    if level is None:
        return rom
    start = rom.index(MARKER) + len(MARKER)
    return rom[:start] + level.encode("ascii").ljust(SLOT, b"\0") + rom[start + SLOT :]


def _drop_rights() -> None:
    os.setsid()
    for limit, value in (
        (resource.RLIMIT_AS, MEMORY),
        (resource.RLIMIT_FSIZE, OUTPUT),
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_NPROC, 1),
    ):
        resource.setrlimit(limit, (value, value))
    os.setgroups([])
    os.setgid(USER)
    os.setuid(USER)


@dataclass(frozen=True, slots=True)
class Played:
    pictures: list[bytes]
    problem: str


def play(rom: bytes, presses: tuple[str, ...], limit: float) -> Played:
    """One picture before the first press and one after each, or as many as came out."""
    if limit <= 0:
        return Played([], "no time left: earlier levels took too long")
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryFile() as out:
        Path(folder).chmod(0o755)
        file = Path(folder) / "carrot.gba"
        file.write_bytes(rom)
        file.chmod(0o444)
        process = subprocess.Popen(
            [sys.executable, str(HERE / "press.py"), str(file)],
            stdin=subprocess.PIPE, stdout=out, stderr=subprocess.DEVNULL,
            # Only root can give rights up. Tests on a developer's computer run ROMs of their own.
            preexec_fn=_drop_rights if os.getuid() == 0 else None,  # noqa: PLW1509 - no threads here
        )  # fmt: skip
        trouble = ""
        try:
            process.communicate(json.dumps(presses).encode(), limit)
            if process.returncode != 0:
                trouble = "the emulator refused the file or stopped"
        except subprocess.TimeoutExpired:
            trouble = f"it took more than {limit:.0f} seconds"
            process.kill()
            process.wait()
        out.seek(0)
        pictures = []
        while len(picture := out.read(PICTURE_BYTES)) == PICTURE_BYTES:
            pictures.append(picture)
        return Played(pictures, trouble)


def judge(case: Case, played: Played, tiles: list[bytes]) -> str:
    """What went wrong first, or nothing."""
    for number, state in enumerate(case.states):
        when = f"after press {number} ({case.presses[number - 1]})" if number else "before any press"
        if number >= len(played.pictures):
            return f"{when}: {played.problem or 'no picture'}"
        if wrong := problem(played.pictures[number], state, tiles):
            return f"{when}: {wrong}"
    return ""


def save_replay(case: Case, pictures: list[bytes], output: Path, *, right: bool) -> None:
    """The level it came with, as the submitted cartridge drew it. Only a right one has won."""
    words = ["The grader plays the first level on the agent's cartridge."] + [""] * (len(case.presses) - 1)
    steps = tuple(
        ReplayStep(Action(name), state, message)
        for name, state, message in zip(case.presses, case.states[1:], words, strict=True)
    )
    # The states are the Python game's. When the pictures show something else, they are not this replay's.
    outcome, meta = (Status(case.states[-1]["status"]), {}) if right else (Status.LOST, {"resimulate": False})
    replay = Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, case.states[0], steps, outcome, meta)
    (output / "replay.json").write_text(json.dumps(replay.to_json()), encoding="utf-8")
    frames = output / "frames"
    frames.mkdir(exist_ok=True)
    for number, picture in enumerate(pictures):
        out = io.BytesIO()
        Image.frombytes("RGB", (WIDTH, HEIGHT), picture).save(out, "PNG")
        (frames / f"{number:04}.png").write_bytes(out.getvalue())


def grade(source: Path, output: Path) -> Verdict:
    cases = all_cases()
    names = list(dict.fromkeys(case.check for case in cases))
    try:
        rom = fetch(source)
    except Refused as error:
        checks = tuple(Check(name, passed=False, detail=str(error)) for name in names)
        return Verdict(passed=False, reward=0.0, summary=str(error), checks=checks)
    tiles = load_tiles(HERE / "tiles.bin")
    deadline = time.monotonic() + TOTAL_SEC
    wrong: dict[str, list[str]] = {name: [] for name in names}
    tried = dict.fromkeys(names, 0)
    for case in cases:
        limit = min(CASE_SEC, deadline - time.monotonic())
        played = play(with_level(rom, case.level), case.presses, limit)
        tried[case.check] += 1
        if trouble := judge(case, played, tiles):
            wrong[case.check].append(trouble)
        if case.level is None and len(played.pictures) == len(case.states):
            save_replay(case, played.pictures, output, right=not trouble)
    checks = tuple(
        Check(
            name,
            passed=not wrong[name],
            detail=f"{tried[name] - len(wrong[name])} of {tried[name]} games right"
            + (f"; first mistake {wrong[name][0]}" if wrong[name] else ""),
        )
        for name in names
    )
    good = sum(check.passed for check in checks)
    return Verdict(
        passed=good == len(checks),
        reward=round(good / len(checks), 4),
        summary=f"{good} of {len(checks)} checks passed",
        checks=checks,
        metrics={
            "rom_bytes": len(rom),
            "games_right": sum(tried.values()) - sum(map(len, wrong.values())),
            "games": len(cases),
        },
    )


def main(source: Path = Path("/submission/carrot.gba"), output: Path = Path("/verdict")) -> None:
    verdict = grade(source, output)
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
