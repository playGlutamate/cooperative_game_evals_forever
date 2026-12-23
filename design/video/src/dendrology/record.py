"""Play the recorded Dendrology Battle rollouts again in the emulator and keep every frame for the trailer.

Build the emulator once, then run this from the repository root:

    playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/build.sh
    uv run python design/video/src/dendrology/record.py

It writes `design/video/out/dendrology/<run>/`: each different picture once, and `index.json` with the
picture of every frame, the frame at which each step starts, and the state after each step. It stops if a
replay does not lead to the state that the rollout recorded.
"""

from __future__ import annotations

import json
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
GAME = ROOT / "playtest_environments/pl/playglutamate/dendrology_battle"
OUT = ROOT / "design/video/out/dendrology"
sys.path[:0] = [str(ROOT), str(GAME / "environment")]

from dendrology_battle.emulator import HEIGHT, WIDTH, Emulator  # noqa: E402
from dendrology_battle.env import DendrologyBattle  # noqa: E402
from dendrology_battle.png import encode_png  # noqa: E402

from interfaces import Action  # noqa: E402

RUNS = {
    "state_opus": "play_with_state/rollouts/claude-opus-5-6",
    "images_opus": "play_from_images/rollouts/claude-opus-5-6",
    "images_haiku": "play_from_images/rollouts/claude-haiku-5-5",
    "duel_opus_pine": "head_to_head/rollouts/claude-opus-5-6_vs_claude-haiku-5-5",
    "duel_opus_ginkgo": "head_to_head/rollouts/claude-haiku-5-5_vs_claude-opus-5-6",
}


def record(name: str) -> str:
    (path,) = (GAME / "derived_tasks" / RUNS[name]).glob("*/replay.json")
    replay = json.loads(path.read_text())
    folder = OUT / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    seen: dict[bytes, int] = {}
    frames: list[int] = []

    def keep(emulator: Emulator) -> None:
        picture = emulator.picture()
        if picture not in seen:
            seen[picture] = len(seen)
            (folder / f"{seen[picture]:04}.png").write_bytes(encode_png(picture, WIDTH, HEIGHT))
        frames.append(seen[picture])

    game = DendrologyBattle(versus=replay["initial_state"]["versus"])
    game.on_frame = keep
    if game.reset(seed=replay["initial_state"]["seed"]) != replay["initial_state"]:
        raise ValueError(f"{name}: the battle starts differently from the rollout")
    starts, views = [], [replay["initial_state"]["view"]]
    for number, step in enumerate(replay["steps"]):
        starts.append(len(frames))
        action = Action(step["action"]["name"], step["action"]["player"], step["action"]["args"])
        if game.step(action).state != step["state"]:
            raise ValueError(f"{name}: step {number} goes differently from the rollout")
        views.append(step["state"]["view"])
    index = {"frames": frames, "starts": starts, "views": views}
    index["actions"] = [step["action"] for step in replay["steps"]]
    (folder / "index.json").write_text(json.dumps(index))
    return f"{name}: {len(frames)} frames, {len(seen)} different, {replay['outcome']}"


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        for line in pool.map(record, RUNS):
            print(line)
