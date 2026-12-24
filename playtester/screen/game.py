"""A game on a screen, as the protocol wants it: reset, act and observe."""

from __future__ import annotations

import base64
from typing import Any

from .actions import Refused, offered, steps_for
from .body import Body, Ended, Shot

Json = dict[str, Any]

_SLICE = 0.1  # seconds of game time between two looks at the picture
# Such a small part of the picture may change, as a blinking cursor does, and it still counts as still.
_SAME = 0.002
_MOST_FRAMES = 60
_QUIET_ACTIONS = 4


class ScreenGame:
    """Answers requests. Between two of them the game stands still, unless it cannot."""

    def __init__(
        self, body: Body, *, size: tuple[int, int], settle: float = 1.0, picture: str = "jpeg"
    ) -> None:
        self._body, self._size, self._settle, self._picture = body, size, settle, picture
        self._moves = False
        self._quiet = 0
        self._over = False
        self._fresh = False
        self._zero = 0.0  # when the player's time began: after the loading
        self._events: list[str] = []
        self._told: set[str] = set()

    def actions(self) -> list[Json]:
        return offered(self._size, gamepad=self._body.has_gamepad)

    def start(self) -> None:
        self._over, self._quiet = False, 0
        self._events, self._told = [], set()
        self._body.start()
        self._moves = self._look_for_movement(self._body.quick_shot())
        self._body.freeze()
        self._fresh = True
        self._zero = self._body.time()

    def answer(self, request: Json) -> Json:
        """The answer to one request, without its id. Raises Ended if the program crashed."""
        op = request.get("op")
        if op == "reset":
            if not self._fresh:  # The first reset comes right after the start: once is enough.
                self.start()
            self._fresh = False
            return self._observation(request, "A new game has started.")
        if op == "observe":
            return self._observation(request, "")
        if op == "act":
            return self._act(request)
        return {"ok": False, "status": self._status, "error": f"Unknown op {op!r}."}

    @property
    def _status(self) -> str:
        return "over" if self._over else "playing"

    def _act(self, request: Json) -> Json:
        name, arguments = str(request.get("name")), request.get("arguments") or {}
        try:
            if self._over:
                raise Refused("The program has ended. Start it again.")
            if not isinstance(arguments, dict):
                raise Refused("The arguments must be an object.")
            steps = steps_for(name, arguments, self._size, gamepad=self._body.has_gamepad)
        except Refused as error:
            return {"ok": False, "status": self._status, "error": str(error)}

        wanted = int(request.get("frames") or 0)
        total = sum(step.seconds for step in steps)
        frames: list[Shot] = []
        self._fresh = False
        before, started = self._body.quick_shot(), self._body.time()
        try:
            self._body.thaw()
            for step in steps:
                step.do(self._body)
                left = step.seconds
                while wanted and left > total / _MOST_FRAMES and len(frames) < _MOST_FRAMES:
                    part = min(left, max(_SLICE, total / _MOST_FRAMES))
                    self._body.run(part)
                    frames.append(self._body.shot())
                    left -= part
                if left > 0:
                    self._body.run(left)
            after = self._wait_until_still(before, waited=name == "wait")
        except Ended as end:
            if end.crashed:
                raise
            self._over = True
            return {"ok": True, "status": "over", "text": str(end), "events": [str(end)]}
        finally:
            if not self._over:
                self._body.freeze()

        self._quiet = self._quiet + 1 if after.changed(before) == 0 and name != "wait" else 0
        if self._quiet and self._quiet % _QUIET_ACTIONS == 0:
            self._events.append(f"The last {self._quiet} actions changed nothing in the picture.")
        passed = self._body.time() - started
        answer = self._observation(request, f"{passed:.1f} seconds of game time have passed.")
        if wanted:
            answer["frames"] = [_text(shot.packed(self._picture)) for shot in _spread(frames, wanted)]
        return answer

    def _wait_until_still(self, before: Shot, *, waited: bool) -> Shot:
        """Give the game time to show what the input did. A game that moves by itself gets no more than a
        moment: in there, time is part of the game."""
        moved_before = self._moves
        last = self._body.quick_shot() if waited else before
        self._moves = self._look_for_movement(last)
        shot = self._body.quick_shot()
        limit = 0.0 if moved_before or waited else self._settle
        while self._moves and limit > 0:
            last = shot
            self._moves = self._look_for_movement(last)
            shot = self._body.quick_shot()
            limit -= _SLICE
        return shot

    def _look_for_movement(self, last: Shot) -> bool:
        self._body.run(_SLICE)
        return self._body.quick_shot().changed(last) > _SAME

    def _observation(self, request: Json, text: str) -> Json:
        shot = self._body.shot()
        events, self._events = [*self._events, *self._body.news()], []
        if shot.is_blank():
            events.append(
                "The picture has only one colour. The game may still be loading, or it draws nothing."
            )
        notice = self._body.notice()
        if notice and notice not in self._told:
            self._told.add(notice)
            events.append(notice)
        movement = "The picture moves by itself." if self._moves else "The picture is still."
        answer: Json = {
            "ok": True,
            "status": self._status,
            "text": f"{text} {movement}".strip(),
            "events": events,
            "state": self._body.measures(),
            "time": round(self._body.time() - self._zero, 2),
        }
        problems = self._body.problems()
        if problems:
            answer["problems"] = problems
        if request.get("screenshot"):
            answer["screenshot"] = _text(shot.packed(self._picture))
        return answer


def _text(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _spread(frames: list[Shot], wanted: int) -> list[Shot]:
    """So many of them, evenly spread. The end of the action is not among them: that is the screenshot."""
    if len(frames) <= wanted:
        return frames
    return [frames[(2 * number + 1) * len(frames) // (2 * wanted)] for number in range(wanted)]
