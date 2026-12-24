"""Lets `playtester` play a text game that uses print() and input(), without a change to it.

What the game prints is what a player sees. Whenever it asks for a line, the player types one. Pauses of
time.sleep() are skipped. When the program ends, the game is over, and a new one is the program started again.
"""

from __future__ import annotations

import atexit
import builtins
import os
import re
import sys
import time
from typing import Any, NoReturn

from playtester_adapter import PROTOCOL, Refused, Tester, connect_to_tester

LONGEST = 20_000
CONTROL = re.compile(r"\x1b(\[[0-9;?]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\)|[()][A-Z0-9]|[=>78])")
ENTER = {
    "name": "enter",
    "description": "Type a line and press Enter, as the game asks. It may be empty",
    "arguments": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
}


class _Screen:
    """In place of sys.stdout: passes everything on, and remembers it for the player."""

    def __init__(self, real: Any) -> None:
        self._real = real
        self.shown: list[str] = []

    def write(self, text: str) -> int:
        self.shown.append(text)
        self._real.write(text)
        return len(text)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)

    def take(self) -> str:
        """What the player has not seen yet, without colours and other control codes."""
        text = CONTROL.sub("", "".join(self.shown))
        self.shown.clear()
        # a line that is written over, as progress bars do, shows only its last state
        lines = [line.rstrip("\r").rpartition("\r")[2].rstrip() for line in text.split("\n")]
        return "\n".join(lines).strip("\n")[-LONGEST:]


class _Keyboard:
    """In place of sys.stdin, for games that read it directly."""

    def __init__(self, bridge: _Bridge, real: Any) -> None:
        self._bridge = bridge
        self._real = real

    def readline(self, size: int = -1) -> str:
        return self._bridge.input() + "\n"

    def __iter__(self) -> _Keyboard:
        return self

    def __next__(self) -> str:
        return self.readline()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)


class _Bridge:
    def __init__(self, tester: Tester) -> None:
        self._tester = tester
        self._screen = _Screen(sys.stdout)
        self._pending: dict[str, Any] | None = None
        self._seen = ""
        self._greeted = False
        self._crashed = False
        self._skipped = 0.0
        self._real_time = time.time
        sys.stdout = self._screen
        sys.stdin = _Keyboard(self, sys.stdin)
        builtins.input = self.input
        sys.exit = self._exit
        time.sleep = lambda seconds: self._sleep(float(seconds))
        time.time = lambda: self._real_time() + self._skipped
        atexit.register(self._program_ends)

    def _sleep(self, seconds: float) -> None:
        self._skipped += max(0.0, seconds)

    def input(self, prompt: object = "") -> str:
        """The game asks for a line. So the player has seen what the last one did, and it is their turn."""
        print(prompt, end="", flush=True)
        if not self._greeted:
            self._greeted = True
            self._tester.send(self._hello())
        self._seen = self._screen.take()
        if self._pending is not None:
            self._answer(self._pending)
        while (request := self._tester.receive()) is not None:
            try:
                line = self._take(request)
            except Refused as refusal:
                self._tester.send({"id": request.get("id"), "ok": False, "error": str(refusal)})
                continue
            if line is not None:
                self._pending = request
                # as a terminal shows it, for the log
                self._screen.write(line + "\n")
                self._screen.shown.clear()
                return line
        self._leave()

    def _take(self, request: dict[str, Any]) -> str | None:
        op = request.get("op")
        if op == "observe":
            self._answer(request)
        elif op == "quit":
            self._tester.send({"id": request.get("id"), "ok": True})
            self._leave()
        elif op != "act":
            raise Refused(f"Unknown op: {op}")
        elif request.get("name") != "enter":
            raise Refused(f"There is no action {request.get('name')}. The only one is: enter.")
        elif not isinstance(text := (request.get("arguments") or {}).get("text"), str):
            raise Refused("enter needs the argument text.")
        else:
            return " ".join(text.splitlines())
        return None

    def _hello(self) -> dict[str, Any]:
        main = sys.modules.get("__main__")
        file = os.path.basename(str(getattr(main, "__file__", None) or sys.argv[0]))
        return {
            "op": "hello",
            "protocol": PROTOCOL,
            "token": os.environ.get("PLAYTESTER_TOKEN", ""),
            "game": os.path.splitext(file)[0] or "A text game",
            "engine": "python console",
            "about": str(getattr(main, "__doc__", None) or "").strip(),
            "actions": [ENTER],
            "can": ["seed"],
        }

    def _answer(self, request: dict[str, Any], status: str = "playing") -> None:
        self._pending = None
        text = self._seen or (
            "The program has ended." if status == "over" else "(The game waits for a line.)"
        )
        self._tester.send({"id": request.get("id"), "ok": True, "status": status, "text": text})

    def _exit(self, code: Any = None) -> NoReturn:
        self._crashed = code not in (None, 0)
        raise SystemExit(code)

    def _leave(self) -> NoReturn:
        self._screen.flush()
        sys.stderr.flush()
        os._exit(0)

    def _program_ends(self) -> None:
        """The last words are the end of the game. After a crash, the tester hears nothing."""
        if self._crashed or getattr(sys, "last_value", None) is not None or not self._greeted:
            return
        self._seen = self._screen.take()
        request = self._pending
        while request is not None or (request := self._tester.receive()) is not None:
            if request.get("op") in ("observe", "act") and (
                request is self._pending or request["op"] == "observe"
            ):
                self._answer(request, "over")
            elif request.get("op") == "quit":
                self._tester.send({"id": request.get("id"), "ok": True})
                break
            else:
                self._tester.send({"id": request.get("id"), "ok": False, "error": "The game has ended."})
            request = None
        self._leave()


def connect() -> bool:
    """False if nobody tests the game."""
    tester = connect_to_tester()
    if tester is None:
        return False
    # other programs that the game starts are not the game
    del os.environ["PLAYTESTER_ADDRESS"]
    _Bridge(tester)
    return True
