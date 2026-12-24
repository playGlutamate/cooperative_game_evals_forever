"""A game on a screen, as the protocol wants it: reset, act and observe."""

from __future__ import annotations

import base64
from typing import Any

from ..controls import key_name
from .actions import LONGEST, TAP, Refused, Step, offered, steps_for
from .body import Body, Ended, Shot

Json = dict[str, Any]

_SLICE = 0.1  # seconds of game time between two looks at the picture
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
        self._ended = "playing"  # or how the game itself says that it has ended
        self._about: Json = {}
        self._offers: list[Json] = []
        self._own_problems: list[str] = []
        self._fresh = False
        self._zero = 0.0  # when the player's time began: after the loading
        self._events: list[str] = []
        self._told: set[str] = set()

    def actions(self) -> list[Json]:
        """The usual controls and the game's own actions, of which the game may have only one kind."""
        about = self._about
        own = [
            {key: one[key] for key in ("name", "description", "arguments")}
            for one in about.get("actions", ())
        ]
        if not about.get("controls", True) and own:
            return own
        names = {one["name"] for one in own}
        usual = offered(self._size, gamepad=self._body.has_gamepad)
        return [one for one in usual if one["name"] not in names] + own

    @property
    def about(self) -> Json:
        return self._about

    def start(self) -> None:
        self._over, self._quiet = False, 0
        self._events, self._told = [], set()
        self._body.start()
        self._moves = self._look_for_movement(self._body.quick_shot())
        self._body.freeze()
        self._fresh = True
        self._zero = self._body.time()
        self._ended = "playing"
        self._about = self._body.about()
        self._offers = self.actions()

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
        return "over" if self._over else self._ended

    def _act(self, request: Json) -> Json:
        name, arguments = str(request.get("name")), request.get("arguments") or {}
        try:
            if self._over:
                raise Refused("The program has ended. Start it again.")
            if self._ended != "playing":
                raise Refused("The game has ended.")
            if not isinstance(arguments, dict):
                raise Refused("The arguments must be an object.")
            steps = self._own_steps(name, arguments) or steps_for(
                name, arguments, self._body.size, gamepad=self._body.has_gamepad
            )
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

    def _own_steps(self, name: str, arguments: Json) -> list[Step]:
        """For an action that the game itself has named. Empty for the usual ones."""
        if name not in {one["name"] for one in self._offers}:
            real = ", ".join(one["name"] for one in self._offers)
            raise Refused(f"There is no action {name}. The actions are: {real}.")
        action = next((one for one in self._about.get("actions", ()) if one["name"] == name), None)
        if action is None:
            return []
        seconds = float(action.get("seconds") or TAP)
        if action.get("press"):
            keys = [key_name(key) for key in action["press"]]
            return steps_for("press", {"keys": keys, "seconds": seconds}, self._body.size, gamepad=False)
        done = self._body.act(name, arguments)
        if done.get("refused"):
            raise Refused(done["refused"])
        if done.get("problem"):
            self._own_problems.append(done["problem"])
        return [Step(self._until_done if done.get("pending") else lambda body: None, seconds)]

    def _until_done(self, body: Body) -> None:
        """An action of the game's own that takes time, such as one that waits for a timer."""
        end = body.time() + LONGEST
        while (done := body.acted()) is None and body.time() < end:
            body.run(_SLICE)
        # Too late for a refusal: time has passed. The player is told all the same.
        if done and done.get("refused"):
            self._events.append(done["refused"])
        if done and done.get("problem"):
            self._own_problems.append(done["problem"])
        if done is None:
            self._own_problems.append(f"An action was not done after {LONGEST:g} seconds of game time.")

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
        said = {} if self._over else self._body.look()
        if said.get("status") in ("playing", "won", "lost", "over"):
            self._ended = said["status"]
        events += [str(event) for event in said.get("events") or ()]
        answer: Json = {
            "ok": True,
            "status": self._status,
            "text": "\n".join(filter(None, [str(said.get("text") or ""), f"{text} {movement}".strip()])),
            "events": events,
            "state": {**self._body.measures(), **self._own_state(said)},
            "time": round(self._body.time() - self._zero, 2),
        }
        problems, self._own_problems = [*self._own_problems, *self._body.problems()], []
        problems += [str(problem) for problem in said.get("problems") or ()]
        if problems:
            answer["problems"] = problems
        if request.get("screenshot"):
            answer["screenshot"] = _text(shot.packed(self._picture))
        if not self._over:
            # a page may name its actions late, or others for each of its screens
            self._about = self._body.about()
            if (now := self.actions()) != self._offers:
                self._offers = answer["actions"] = now
        return answer

    @staticmethod
    def _own_state(said: Json) -> Json:
        state = said.get("state")
        return state if isinstance(state, dict) else {} if state is None else {"state": state}


def _text(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _spread(frames: list[Shot], wanted: int) -> list[Shot]:
    """So many of them, evenly spread. The end of the action is not among them: that is the screenshot."""
    if len(frames) <= wanted:
        return frames
    return [frames[(2 * number + 1) * len(frames) // (2 * wanted)] for number in range(wanted)]
