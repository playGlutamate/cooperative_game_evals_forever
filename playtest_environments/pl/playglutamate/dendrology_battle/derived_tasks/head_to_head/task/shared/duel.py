"""What the live session and the verifier agree on: the ROM, the seats and how two choices become a turn."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

from dendrology_battle import view
from dendrology_battle.cartridge import ROM
from dendrology_battle.env import DendrologyBattle

from interfaces import Action, Status
from interfaces.serialization import JsonObject

SEED = 0
PLAYERS = 2
SIDES = ("Eastern white pine", "Ginkgo")
ROOT = "ROOT"
MOST_PRESSES = 4
STOPPED = "stopped playing"
MAX_BAD_CHOICES = 5
BAD_CHOICES = f"made {MAX_BAD_CHOICES} choices in a row that are not allowed"
ROM_SHA256 = Path(__file__).resolve().with_name("rom.sha256")

type OnInput = Callable[[Action, str], None]
"""Gets each console input, and the choice by name if this input completed it."""


class IllegalChoiceError(ValueError):
    """The game does not allow this choice now."""


def check_rom() -> None:
    if hashlib.sha256(ROM.read_bytes()).hexdigest() != ROM_SHA256.read_text(encoding="utf-8").strip():
        raise RuntimeError("this is not the ROM that the task was made for")


class Duel:
    """One battle. Nothing reaches the console before both choices are in, so it cannot give one away."""

    def __init__(self) -> None:
        check_rom()
        self.game = DendrologyBattle(versus=True)
        self.game.reset(SEED)

    @property
    def winner(self) -> int | None:
        return {Status.WON: view.PINE, Status.LOST: view.GINKGO}.get(self.game.status())

    def tree(self, player: int) -> JsonObject:
        """What both players may know about one tree."""
        shown = self.game.player_view(player)
        tree: JsonObject = shown[shown["you_are"]]
        return {k: v for k, v in tree.items() if k != "root_ready"}

    def moves(self, player: int) -> list[JsonObject]:
        return list(self.game.player_view(player)["moves"])

    def options(self, player: int) -> dict[str, bool]:
        """Every choice by name, and whether the game allows it now."""
        shown = self.game.player_view(player)
        options = {str(m["name"]): bool(m["enough_sap"]) for m in shown["moves"]}
        return options | {ROOT: bool(shown[shown["you_are"]]["root_ready"])}

    def play(self, choices: Sequence[str], on_input: OnInput | None = None) -> None:
        """Play one turn. `on_input` hears of every input after the console has dealt with it."""
        for player, choice in enumerate(choices):
            if self.winner is not None or not self.options(player).get(choice, False):
                raise IllegalChoiceError(f"player {player + 1} cannot choose {choice!r} now")
        pine, ginkgo = choices
        self._send(
            Action("choose", view.GINKGO, {"choice": self._number(view.GINKGO, ginkgo)}), on_input, ginkgo
        )
        for button in self._buttons(pine):
            self._send(Action(button), on_input)
        self._send(Action("a"), on_input, pine)

    def _number(self, player: int, choice: str) -> int:
        """1 to 4 for a move, 5 for ROOT, as the console counts."""
        return list(self.options(player)).index(choice) + 1

    def _buttons(self, choice: str) -> Iterator[str]:
        """What brings the pine's cursor to its choice. Each is worked out after the last was pressed."""
        if choice == ROOT:
            yield from self._until(ROOT, lambda: "left")
            return
        yield from self._until("MOVE", lambda: "right")
        yield "a"
        # Moves 1 and 2 are the left column, 3 and 4 the right one.
        column, row = divmod(self._number(view.PINE, choice) - 1, 2)

        def towards() -> str:
            now_column, now_row = divmod(self._number(view.PINE, self._cursor()) - 1, 2)
            if now_row != row:
                return "down" if row else "up"
            return "right" if column > now_column else "left"

        yield from self._until(choice, towards)

    def _cursor(self) -> str:
        return str(self.game.view()["menu"]["cursor"])

    def _until(self, target: str, button: Callable[[], str]) -> Iterator[str]:
        for _ in range(MOST_PRESSES):
            if self._cursor() == target:
                return
            yield button()
        raise RuntimeError(f"the cursor never reached {target}")

    def _send(self, action: Action, on_input: OnInput | None, choice: str = "") -> None:
        if self.game.step(action).message:
            raise RuntimeError(f"the console refused {action}")
        if on_input:
            on_input(action, choice)
