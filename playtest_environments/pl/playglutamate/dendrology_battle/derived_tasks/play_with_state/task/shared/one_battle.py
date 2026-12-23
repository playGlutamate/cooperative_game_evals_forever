"""One battle, one attempt. The session and the verifier each play it in their own emulator."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from dendrology_battle.env import BUTTONS, DendrologyBattle

from interfaces import Action, Status

PRESS_BUDGET = 120
MAX_PRESSES_PER_CALL = 10
BUTTON_NAMES = tuple(BUTTONS)
ROM_SHA256 = Path(__file__).resolve().with_name("rom.sha256")

NEW_CHOICE = "the game had moved on to a new choice"
GAME_OVER = "the game was over"
NO_PRESSES_LEFT = "you had no presses left"


@dataclass(frozen=True, slots=True)
class Pressed:
    """How much of a list was played, and why the rest was not."""

    count: int
    skipped: int
    reason: str


class OneBattle:
    def __init__(self) -> None:
        self.game = DendrologyBattle()
        if self.game.rom_hash != ROM_SHA256.read_text(encoding="utf-8").strip():
            raise RuntimeError("this is not the ROM that the task was made for")
        self.log: list[str] = []

    @property
    def over(self) -> bool:
        return self.game.status() is not Status.PLAYING

    @property
    def presses_left(self) -> int:
        return PRESS_BUDGET - len(self.log)

    def press(self, buttons: list[str]) -> Pressed:
        """Stops when a turn has been played, so no press lands in a turn the player has not seen."""
        turn = self.game.view()["turn"]
        for count, button in enumerate(buttons):
            reason = self._why_stop(turn)
            if reason:
                return Pressed(count, len(buttons) - count, reason)
            self.game.step(Action(button))
            self.log.append(button)
        return Pressed(len(buttons), 0, "")

    def _why_stop(self, turn: int) -> str:
        if self.over:
            return GAME_OVER
        if self.presses_left == 0:
            return NO_PRESSES_LEFT
        return NEW_CHOICE if self.game.view()["turn"] != turn else ""


def valid_presses(buttons: object, names: Sequence[str]) -> bool:
    return (
        isinstance(buttons, list)
        and 1 <= len(buttons) <= MAX_PRESSES_PER_CALL
        and all(button in names for button in buttons)
    )


def describe(pressed: Pressed, left: int) -> str:
    """The line below the state or the picture. It says what was pressed and nothing about the game."""
    total = pressed.count + pressed.skipped
    skipped = f" Left out {pressed.skipped}, because {pressed.reason}." if pressed.skipped else ""
    return f"Pressed {pressed.count} of {total}.{skipped}\n{budget_line(left)}"


def budget_line(left: int) -> str:
    return f"Presses left: {left} of {PRESS_BUDGET}."
