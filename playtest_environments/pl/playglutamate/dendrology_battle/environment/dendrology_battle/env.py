"""The battle as a `GameEnvironment`: press a button, and the game runs until it waits again."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

from dendrology_battle import view
from dendrology_battle.cartridge import CHOICES, ROM, Cartridge
from dendrology_battle.emulator import HEIGHT, WIDTH, Emulator, EmulatorError, Key
from dendrology_battle.png import encode_png
from interfaces.environment import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

ENVIRONMENT_ID = "playglutamate/dendrology_battle"
ENVIRONMENT_VERSION = "1.0.0"

BUTTONS = {
    "a": Key.A,
    "b": Key.B,
    "up": Key.UP,
    "down": Key.DOWN,
    "left": Key.LEFT,
    "right": Key.RIGHT,
    "select": Key.SELECT,
}
CHOOSE = "choose"
LETTERS = {"A": "a", "B": "b", "U": "up", "D": "down", "L": "left", "R": "right", "S": "select"}
CHOICE_LETTERS = "".join(map(str, CHOICES))
_LETTER_OF = {name: letter for letter, name in LETTERS.items()}

# The game reads the buttons once a frame, but a frame that draws much can take longer than one.
HOLD_FRAMES = 4
# It waits for input once a menu has stood this long. Shorter gaps occur while it takes a press in.
SETTLED_FRAMES = 12
# Two minutes. The longest animation takes seconds, so the ROM has hung.
STUCK_FRAMES = 7200


class DendrologyBattle(GameEnvironment):
    """The pine is player 0 and presses buttons. In versus the ginkgo is player 1 and uses `choose`.

    A saved state is the seed and the log of accepted actions, a letter each. Loading replays the log, or
    only its end when this game is already partway through it, so stepping through a replay stays fast.
    """

    def __init__(self, rom: Path = ROM, *, versus: bool = False) -> None:
        data = rom.read_bytes()
        self.rom_hash = hashlib.sha256(data).hexdigest()
        self.on_frame: Callable[[Emulator], None] | None = None
        """Called after every frame, for recordings: read `picture()` and `sound()` from what it is given."""
        self._cartridge = Cartridge(data)
        self._versus = versus
        self._seed = 0
        self._log = ""
        self.reset()

    @property
    def versus(self) -> bool:
        return self._versus

    def reset(self, seed: int = 0) -> JsonObject:
        """Seed 0 is the ROM's own. Returns when the game first waits for input."""
        self._cartridge.switch_on(seed, versus=self._versus)
        self._seed, self._log = seed, ""
        self._cartridge.wait_for_boot()
        self._run_until_waiting()
        return self.state()

    def step(self, action: Action) -> StepResult:
        """After the end, and when the ginkgo has already chosen, nothing happens and nothing is logged."""
        letter = self._letter(action)
        if self.status() is not Status.PLAYING:
            return StepResult(self.state(), self.status(), changed=False, message="the battle is over")
        before = self._cartridge.block()
        if letter in CHOICE_LETTERS and not view.awaits_ginkgo(before):
            return StepResult(
                self.state(), self.status(), changed=False, message="the choice is already made"
            )
        accepted = self._apply(letter)
        message = "" if accepted else "not possible now, choose again"
        return StepResult(self.state(), self.status(), self._cartridge.block() != before, message)

    def state(self) -> JsonObject:
        """Everything, with both players' choices. In versus, show players `player_view` instead."""
        return {
            "rom": self.rom_hash[:16],
            "seed": self._seed,
            "versus": self._versus,
            "log": self._log,
            "view": self.view(),
            "status": self.status().value,
        }

    def load_state(self, state: JsonObject) -> None:
        if state["rom"] != self.rom_hash[:16]:
            raise ValueError("this state was saved with another ROM")
        versus, seed, log = bool(state["versus"]), int(state["seed"]), str(state["log"])
        same_game = (versus, seed) == (self._versus, self._seed) and log.startswith(self._log)
        if not same_game:
            self._versus = versus
            self.reset(seed)
        for letter in log[len(self._log) :]:
            if letter not in LETTERS and not (versus and letter in CHOICE_LETTERS):
                raise ValueError(f"unknown action {letter!r} in the log")
            if self.status() is not Status.PLAYING:
                raise ValueError("the log goes on after the end of the battle")
            self._apply(letter)
        if self.view() != state["view"]:
            raise ValueError("the log does not lead to the state it was saved with")

    def view(self) -> JsonObject:
        """What the screen shows. See `view.game_view`."""
        return view.game_view(self._cartridge.block())

    def player_view(self, player: int) -> JsonObject:
        """In versus, what one side may know. See `view.versus_view`."""
        return view.versus_view(self._cartridge.block(), player)

    def players_to_act(self) -> tuple[int, ...]:
        """Whose input the game is waiting for. In versus, tell a player only of themselves."""
        return view.players_to_act(self._cartridge.block())

    def status(self) -> Status:
        return view.status(self._cartridge.block())

    def action_names(self) -> tuple[str, ...]:
        return (*BUTTONS, CHOOSE) if self._versus else tuple(BUTTONS)

    def picture(self) -> bytes:
        """The screen as 240x160 pixels, 3 bytes each (red, green, blue)."""
        return self._cartridge.emulator.picture()

    def render_png(self) -> bytes:
        return encode_png(self.picture(), WIDTH, HEIGHT)

    def _letter(self, action: Action) -> str:
        """The action as it is written in the log. Refuses what this player cannot do in any situation."""
        if action.name in BUTTONS and action.player == view.PINE:
            return _LETTER_OF[action.name]
        if self._versus and action.name == CHOOSE and action.player == view.GINKGO:
            choice = action.args.get("choice")
            if type(choice) is not int or choice not in CHOICES:
                raise ValueError(f'choose needs {{"choice": {CHOICES[0]} to {CHOICES[-1]}}}')
            return str(choice)
        raise ValueError(f"player {action.player} cannot do {action.name!r}")

    def _apply(self, letter: str) -> bool:
        """Plays and logs one letter. False if the ROM refused it: that takes time too, so it is logged."""
        self._log += letter
        if letter in LETTERS:
            self._press(BUTTONS[LETTERS[letter]])
            return True
        return self._choose(int(letter))

    def _press(self, key: Key) -> None:
        emulator = self._cartridge.emulator
        emulator.set_keys(key)
        for _ in range(HOLD_FRAMES):
            self._frame(draw=False)
        emulator.set_keys(Key.NONE)
        self._run_until_waiting()

    def _choose(self, choice: int) -> bool:
        self._cartridge.answer(choice)
        for _ in range(STUCK_FRAMES):
            self._frame(draw=False)
            if not self._cartridge.answer_pending():
                break
        else:
            raise EmulatorError("the ROM did not take the ginkgo's choice")
        accepted = not view.awaits_ginkgo(self._cartridge.block())
        self._run_until_waiting()
        return accepted

    def _run_until_waiting(self) -> None:
        """Ends on a drawn frame: the picture is only skipped while the game is busy."""
        still = 0
        for _ in range(STUCK_FRAMES):
            block = self._cartridge.block()
            waiting = view.is_over(block) or bool(view.players_to_act(block))
            still = still + 1 if waiting else 0
            if still > SETTLED_FRAMES:
                return
            self._frame(draw=waiting)
        raise EmulatorError("the game stopped answering")

    def _frame(self, *, draw: bool) -> None:
        emulator = self._cartridge.emulator
        emulator.run(draw=draw or self.on_frame is not None)
        if self.on_frame:
            self.on_frame(emulator)
