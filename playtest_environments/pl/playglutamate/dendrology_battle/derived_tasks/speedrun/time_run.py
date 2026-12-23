"""Time a run without Docker: `uv run python <this file> <run.txt>`. Build the emulator first."""

from __future__ import annotations

import json
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent
ENVIRONMENT = TASK.parents[1] / "environment"
sys.path[:0] = [str(ENVIRONMENT), str(TASK / "task" / "workspace")]

from dendrology_battle import emulator  # noqa: E402

sys.modules["gba"] = emulator  # its name in the task's images
import clock  # noqa: E402


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    rom = (ENVIRONMENT / "rom" / "dendrology_battle.gba").read_bytes()
    try:
        result = clock.play(rom, clock.read_run(clock.read_file(Path(sys.argv[1]))))
    except (OSError, ValueError, emulator.EmulatorError) as error:
        sys.exit(f"cannot play this: {error}")
    seconds = round(result.frames / clock.FRAME_RATE, 2)
    answer = {"outcome": result.outcome, "frames": result.frames, "seconds": seconds}
    if result.outcome != "won":
        answer["problem"] = "the pine lost" if result.outcome == "lost" else "the battle was not over"
    print(json.dumps(answer))


if __name__ == "__main__":
    main()
