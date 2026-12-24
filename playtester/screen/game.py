"""A game on a screen, as the protocol wants it: reset, act and observe."""

from __future__ import annotations

import base64
from typing import Any

from ..controls import key_name
from .actions import Refused, Step, offered, steps_for
from .body import Body, Ended, Shot

Json = dict[str, Any]

_SLICE = 0.1  # seconds of game time between two looks at the picture
_MOST_FRAMES = 60
_QUIET_ACTIONS = 4
_LONGEST_OWN = 15.0  # seconds of game time for an action of the game's own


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
        self._ending = "playing"  # what the game itself says
        self._own: dict[str, Json] = {}
        self._listed: list[Json] = []
        self._sent: list[Json] = []  # what the tester knows
        self._first: list[Json] = []
        self._unfinished = False
        self.about = ""
        self.name = ""

    def actions(self) -> list[Json]:
        return self._listed or offered(self._size, gamepad=self._body.has_gamepad)

    def hello_actions(self) -> list[Json]:
        self._sent = self._first = self.actions()
        return self._sent

    def _look(self) -> Json:
        """What the game says about itself, and what can be done in it now."""
        said = self._body.look()
        self.about = said.get("about") or self.about
        self.name = said.get("name") or self.name
        self._ending = said.get("status") or "playing"
        own = [one for one in said.get("actions") or [] if one.get("name")]
        self._own = {one["name"]: one for one in own}
        general = [
            one for one in offered(self._size, gamepad=self._body.has_gamepad) if one["name"] not in self._own
        ]
        # Whoever names the game's own actions wants those to be used, and says which others are to stay.
        kept = said.get("controls")
        if isinstance(kept, bool):
            kept = [one["name"] for one in general] if kept else []
        if kept is None:
            kept = [] if own else [one["name"] for one in general]
        shown = [{key: one[key] for key in ("name", "description", "arguments")} for one in own]
        self._listed = shown + [one for one in general if one["name"] in kept]
        return said

    def start(self) -> None:
        self._over, self._quiet = False, 0
        self._events, self._told = [], set()
        self._body.start()
        self._moves = self._look_for_movement(self._body.quick_shot())
        self._body.freeze()
        self._events += self._look().get("events") or []
        self._fresh = True
        self._zero = self._body.time()

    def answer(self, request: Json) -> Json:
        """The answer to one request, without its id. Raises Ended if the program crashed."""
        op = request.get("op")
        if op == "reset":
            if not self._fresh:  # The first reset comes right after the start: once is enough.
                self.start()
            self._fresh = False
            self._sent = self._first  # The tester goes back to the list of the hello.
            return self._observation(request, "A new game has started.")
        if op == "observe":
            return self._observation(request, "")
        if op == "act":
            return self._act(request)
        return {"ok": False, "status": self._status, "error": f"Unknown op {op!r}."}

    @property
    def _status(self) -> str:
        return "over" if self._over else self._ending

    def _act(self, request: Json) -> Json:
        name, arguments = str(request.get("name")), request.get("arguments") or {}
        try:
            if self._over:
                raise Refused("The program has ended. Start it again.")
            if self._ending != "playing":
                raise Refused("The game has ended. Start it again.")
            if not isinstance(arguments, dict):
                raise Refused("The arguments must be an object.")
            own = self._own.get(name)
            if own is None:
                steps = steps_for(name, arguments, self._body.size, gamepad=self._body.has_gamepad)
            elif own.get("press"):
                held = {"keys": [key_name(key) for key in own["press"]], "seconds": own.get("seconds") or 0.1}
                steps = steps_for("press", held, self._body.size, gamepad=False)
            else:
                steps = self._begin(name, arguments, own)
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
            self._finish(name)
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

    def _begin(self, name: str, arguments: Json, own: Json) -> list[Step]:
        """One of the game's own actions. If the game refuses it, no time has passed."""
        answer = self._body.act(name, arguments)
        if answer.get("refused"):
            raise Refused(str(answer["refused"]))
        self._unfinished = not answer.get("done")
        return [Step(lambda body: None, float(own.get("seconds") or 0))]

    def _finish(self, name: str) -> None:
        """An action of the game's own that waits, for an animation for example, gets the time for it."""
        left = _LONGEST_OWN
        while self._unfinished and left > 0:
            self._body.run(_SLICE)
            left -= _SLICE
            answer = self._body.progress()
            self._unfinished = not answer.get("done")
            if answer.get("refused"):
                self._events.append(str(answer["refused"]))
        if self._unfinished:
            self._unfinished = False
            self._events.append(f"{name} was not finished after {_LONGEST_OWN:g} seconds.")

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
        return self._body.quick_shot().changed(last) > 0

    def _observation(self, request: Json, text: str) -> Json:
        shot = self._body.shot()
        said = self._look()
        events, self._events = [*self._events, *(said.get("events") or []), *self._body.news()], []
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
            "text": f"{said.get('text') or ''}\n{text} {movement}".strip(),
            "events": events,
            "state": {**self._body.measures(), **(said.get("state") or {})},
            "time": round(self._body.time() - self._zero, 2),
        }
        problems = self._body.problems()
        if problems:
            answer["problems"] = problems
        if self._listed != self._sent:
            self._sent = answer["actions"] = self._listed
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
