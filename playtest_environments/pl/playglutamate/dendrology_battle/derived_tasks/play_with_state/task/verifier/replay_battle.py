"""Presses the recorded buttons again in its own emulator. Only that battle decides who won."""

from __future__ import annotations

import json
from pathlib import Path

from dendrology_battle.emulator import HEIGHT, WIDTH, Emulator
from dendrology_battle.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from dendrology_battle.png import encode_png
from one_battle import BUTTON_NAMES, PRESS_BUDGET, OneBattle

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
MAX_BYTES = 100_000
# The viewer shows a clip picture for 120 ms, which is 7 frames of the console.
FRAMES_PER_CLIP_PICTURE = 7
LOG_CHECK = "button log is valid"
WIN_CHECK = "the pine wins"

type Pictures = dict[str, bytes]


class InvalidLogError(ValueError):
    """The log is not one the session could have written."""


def read_log(path: Path) -> list[str]:
    if not path.is_file():
        raise InvalidLogError("session.json is missing")
    if path.stat().st_size > MAX_BYTES:
        raise InvalidLogError("session.json is too large")
    try:
        data = json.loads(path.read_bytes())
    except (ValueError, RecursionError) as error:
        raise InvalidLogError("session.json is not valid JSON") from error
    buttons = data.get("buttons") if isinstance(data, dict) else None
    if not isinstance(buttons, list):
        raise InvalidLogError("session.json has no list of buttons")
    if len(buttons) > PRESS_BUDGET:
        raise InvalidLogError(f"{len(buttons)} presses is over the budget of {PRESS_BUDGET}")
    if any(button not in BUTTON_NAMES for button in buttons):
        raise InvalidLogError("the log contains an unknown button")
    return buttons


class Camera:
    """Collects one picture of each state, and those of the animation that led to it."""

    def __init__(self, battle: OneBattle) -> None:
        self.pictures: Pictures = {}
        self._battle = battle
        self._last = b""
        self._clip: list[bytes] = []
        self._frames = 0
        self.take(0)
        battle.game.on_frame = self._film

    def take(self, state: int) -> None:
        """Files the state's own picture as 0003.png and its animation as 0003_000.png, 0003_001.png..."""
        for number, picture in enumerate(self._clip):
            self.pictures[f"{state:04}_{number:03}.png"] = encode_png(picture, WIDTH, HEIGHT)
        self._last = self._battle.game.picture()
        self.pictures[f"{state:04}.png"] = encode_png(self._last, WIDTH, HEIGHT)
        self._clip = []

    def _film(self, emulator: Emulator) -> None:
        self._frames += 1
        if self._frames % FRAMES_PER_CLIP_PICTURE == 0 and (picture := emulator.picture()) != self._last:
            self._clip.append(picture)
            self._last = picture


def replay_log(buttons: list[str]) -> tuple[Replay, Pictures]:
    battle = OneBattle()
    game, camera = battle.game, Camera(battle)
    initial = game.state()
    steps: list[ReplayStep] = []
    for number, button in enumerate(buttons, 1):
        if battle.over:
            raise InvalidLogError("the log goes on after the end of the battle")
        action = Action(button)
        steps.append(ReplayStep(action, game.step(action).state))
        camera.take(number)
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, initial, tuple(steps), game.status()), camera.pictures


def judge(replay: Replay) -> Verdict:
    end = (replay.steps[-1].state if replay.steps else replay.initial_state)["view"]
    pine, ginkgo = end["pine"], end["ginkgo"]
    won = replay.outcome is Status.WON
    summary = {
        Status.WON: f"won in {end['turn']} turns with {pine['vigor']} of {pine['max_vigor']} Vigor left",
        Status.LOST: f"lost after {end['turn']} turns, the foe had {ginkgo['vigor']} Vigor left",
        Status.PLAYING: f"stopped in turn {end['turn'] + 1}, before the battle was decided",
    }[replay.outcome]
    return Verdict(
        passed=won,
        # Half of the share of the foe's Vigor that was taken, so a near miss stays far from a win.
        reward=1.0 if won else round((1 - ginkgo["vigor"] / ginkgo["max_vigor"]) / 2, 3),
        summary=summary,
        checks=(Check(LOG_CHECK, passed=True), Check(WIN_CHECK, passed=won, detail=summary)),
        metrics={
            "presses_used": len(replay.steps),
            "press_budget": PRESS_BUDGET,
            "turns": end["turn"],
            "pine_vigor_left": pine["vigor"],
            "foe_vigor_left": ginkgo["vigor"],
        },
    )


def grade(path: Path) -> tuple[Verdict, Replay | None, Pictures]:
    try:
        replay, pictures = replay_log(read_log(path))
    except InvalidLogError as error:
        reason = str(error)
        checks = (Check(LOG_CHECK, passed=False, detail=reason), Check(WIN_CHECK, passed=False))
        return Verdict(passed=False, reward=0.0, summary=f"invalid log: {reason}", checks=checks), None, {}
    return judge(replay), replay, pictures


def main() -> None:
    verdict, replay, pictures = grade(SUBMISSION)
    if replay is not None:
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
        frames = OUTPUT / "frames"
        frames.mkdir()
        for name, png in pictures.items():
            (frames / name).write_bytes(png)
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
