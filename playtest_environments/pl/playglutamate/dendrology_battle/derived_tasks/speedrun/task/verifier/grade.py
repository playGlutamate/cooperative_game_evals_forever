"""Play the submitted run from power-on, and time it."""

from __future__ import annotations

import io
import json
from pathlib import Path

from clock import FRAME_RATE, BadRunError, Result, play, read_file, read_run
from gba import HEIGHT, WIDTH, Emulator, Key
from PIL import Image

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict

ENVIRONMENT_ID, ENVIRONMENT_VERSION = "playglutamate/dendrology_battle", "1.0.0"
PASS_FRAMES, FULL_MARKS_FRAMES = 1300, 1000
PICTURE_EVERY = 20  # frames, a third of a second
LONG_RUN, LONG_RUN_PICTURE_EVERY = 2400, 200  # a slow run would leave a thousand pictures


def film(rom: bytes, held: list[Key], output: Path) -> Result:
    """Plays the run and saves a picture every third of a second, fewer in a long run, plus the last one."""
    frames = output / "frames"
    frames.mkdir(exist_ok=True)
    shots: list[int] = []

    def shoot(frame: int, console: Emulator) -> None:
        out = io.BytesIO()
        Image.frombytes("RGB", (WIDTH, HEIGHT), console.picture()).save(out, "PNG")
        (frames / f"{len(shots):04}.png").write_bytes(out.getvalue())
        shots.append(frame)

    def after_frame(frame: int, console: Emulator) -> None:
        if frame % (PICTURE_EVERY if frame <= LONG_RUN else LONG_RUN_PICTURE_EVERY) == 1:
            shoot(frame, console)
        latest.append(console)
        del latest[:-1]

    latest: list[Emulator] = []
    result = play(rom, held, after_frame)
    if shots[-1] != result.frames:
        shoot(result.frames, latest[0])
    won = result.outcome == "won"
    steps = tuple(
        ReplayStep(Action("hold", args={"buttons": held[frame - 1].name or "-"}), {"frame": frame})
        for frame in shots[1:]
    )
    outcome = Status.WON if won else Status.LOST
    replay = Replay(
        ENVIRONMENT_ID, ENVIRONMENT_VERSION, {"frame": shots[0]}, steps, outcome, {"resimulate": False}
    )
    (output / "replay.json").write_text(json.dumps(replay.to_json()), encoding="utf-8")
    return result


def grade(source: Path, rom: bytes, output: Path) -> Verdict:
    in_time = f"in {PASS_FRAMES} frames or fewer"
    try:
        held = read_run(read_file(source))
    except BadRunError as error:
        checks = (
            Check("the pine wins", passed=False, detail=str(error)),
            Check(in_time, passed=False, detail=str(error)),
        )
        return Verdict(passed=False, reward=0.0, summary=str(error), checks=checks)
    result = film(rom, held, output)
    won, seconds = result.outcome == "won", round(result.frames / FRAME_RATE, 2)
    passed = won and result.frames <= PASS_FRAMES
    match result.outcome:
        case "won":
            story = f"won in {result.frames} frames ({seconds} seconds)"
        case "lost":
            story = f"lost after {result.frames} frames"
        case _:
            story = f"the battle was not over when the run ended, after {result.frames} frames"
    return Verdict(
        passed=passed,
        reward=round(min(1.0, FULL_MARKS_FRAMES / result.frames), 4) if won else 0.0,
        summary=story,
        checks=(Check("the pine wins", won, story), Check(in_time, passed, story)),
        metrics={"frames": result.frames, "seconds": seconds, "outcome": result.outcome},
    )


def main(source: Path = Path("/submission/run.txt"), output: Path = Path("/verdict")) -> None:
    rom = Path(__file__).resolve().with_name("dendrology_battle.gba").read_bytes()
    verdict = grade(source, rom, output)
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
