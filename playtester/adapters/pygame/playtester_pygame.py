"""Lets `playtester` play a game made with Pygame, also one that you do not change at all.

It takes the place of Pygame's clock, keyboard and mouse. So the game stands still while the player thinks, a
second is always a second of the game, and the same actions lead to the same game.

To tell the player more than the picture shows, put this before your main loop. The module is there only while
`playtester` plays, so nothing of it is in the game that you ship. Every argument may be left out:

    try:
        import playtester_pygame
    except ImportError:
        pass
    else:
        playtester_pygame.connect(
            name="Starfall",
            about="Catch ten stars.",
            observe=lambda: {"text": f"Score {score}", "status": "playing"},
            reset=start_again,
            state=lambda: {"stars": stars},
            actions=[
                {"name": "jump", "description": "Jump up", "press": ["space"], "seconds": 0.3},
                {"name": "buy", "arguments": {<JSON Schema>}, "do": lambda given: shop.buy(given["item"])},
            ],
            controls=False,  # only your actions, no raw keys and mouse
        )

Several players at one keyboard have names, and each has actions of its own. They can act at the same moment:

    playtester_pygame.connect(
        players={
            "red": {"actions": [{"name": "jump", "press": ["w"]}], "observe": lambda: "You are at the left."},
            "blue": {"actions": [{"name": "jump", "press": ["up"]}], "observe": lambda: "You are at the
            right."},
        },
    )
"""

from __future__ import annotations

import atexit
import base64
import inspect
import io
import os
import random
import sys
import time
from collections.abc import Callable, Sequence
from functools import partial
from typing import Any, NoReturn

from playtester_adapter import PROTOCOL, Refused, Tester, connect_to_tester, where

FRAME = 1 / 60
"""Seconds that one frame lasts in a game that does not say it."""
ROUNDING = 1e-6
"""Many small steps do not add up exactly, and an action must not last a frame more because of it."""
LARGEST_SIDE = 1280
FIRST_FRAMES = 3
"""Frames before the hello: the very first one is often empty."""
SETTLE_FRAMES = 2
"""Frames after an action, so that the game has seen the released keys and drawn what they did."""
DEFAULT_SECONDS = {"press": 0.1, "click": 0.1, "drag": 0.3}
BUTTONS = {"left": 1, "middle": 2, "right": 3}
KEY_NAMES = {
    "enter": "return",
    "page_up": "pageup",
    "page_down": "pagedown",
    "shift": "left shift",
    "ctrl": "left ctrl",
    "alt": "left alt",
    "right_shift": "right shift",
    "right_ctrl": "right ctrl",
    "right_alt": "right alt",
}


def _schema(required: Sequence[str], **properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(required)}


_NUMBER = {"type": "number"}
_SECONDS = {"type": "number", "minimum": 0, "maximum": 10}
_BUTTON = {"type": "string", "enum": list(BUTTONS)}
CONTROLS: list[dict[str, Any]] = [
    {
        "name": "press",
        "description": "Hold keys down together for some seconds (0.1 if left out), then release them",
        "arguments": _schema(
            ["keys"],
            keys={
                "type": "array",
                "items": {"type": "string"},
                "minItems": 1,
                "description": "Such as a, 1, up, space, enter, escape, shift, f1",
            },
            seconds=_SECONDS,
        ),
    },
    {
        "name": "click",
        "description": "Click at a place, in pixels from the top left corner of the picture",
        "arguments": _schema(
            ["x", "y"], x=_NUMBER, y=_NUMBER, button=_BUTTON, double={"type": "boolean"}, seconds=_SECONDS
        ),
    },
    {
        "name": "move_mouse",
        "description": "Move the mouse pointer without a click",
        "arguments": _schema(["x", "y"], x=_NUMBER, y=_NUMBER),
    },
    {
        "name": "drag",
        "description": "Press the mouse button at one place, move, and release it at another",
        "arguments": _schema(
            ["x", "y", "to_x", "to_y"],
            x=_NUMBER,
            y=_NUMBER,
            to_x=_NUMBER,
            to_y=_NUMBER,
            button=_BUTTON,
            seconds=_SECONDS,
        ),
    },
    {
        "name": "scroll",
        "description": "Turn the mouse wheel over a place",
        "arguments": _schema(["x", "y"], x=_NUMBER, y=_NUMBER, down=_NUMBER, right=_NUMBER),
    },
    {
        "name": "type_text",
        "description": "Type text on the keyboard",
        "arguments": _schema(["text"], text={"type": "string", "maxLength": 200}),
    },
    {
        "name": "wait",
        "description": "Let time pass without doing anything",
        "arguments": _schema(["seconds"], seconds={"type": "number", "minimum": 0, "maximum": 60}),
    },
]


class _Clock:
    """In place of pygame.time.Clock: says how long a frame should last, and never waits."""

    def __init__(self) -> None:
        self._last = _bridge().now
        self._passed = 0
        self._length = FRAME

    def tick(self, framerate: float = 0) -> int:
        bridge = _bridge()
        self._length = 1 / framerate if framerate > 0 else FRAME
        bridge.advance(max(0.0, self._last + self._length - bridge.now))
        # whole milliseconds, without losing the rest: 60 frames are 1000 of them
        self._passed = round(bridge.now * 1000) - round(self._last * 1000)
        self._last = bridge.now
        return self._passed

    tick_busy_loop = tick

    def get_time(self) -> int:
        return self._passed

    get_rawtime = get_time

    def get_fps(self) -> float:
        return 1 / self._length


class _Keys:
    """In place of what pygame.key.get_pressed returns."""

    def __init__(self, held: set[int]) -> None:
        self._held = frozenset(held)

    def __getitem__(self, key: int) -> bool:
        return key in self._held

    def __len__(self) -> int:
        return 512


class _Act:
    """An action that is being done: when to do what, and when it is over."""

    def __init__(self, request: dict[str, Any], begin: float) -> None:
        self.request = request
        self.begin = begin
        self.steps: list[tuple[float, Callable[[], None]]] = []
        self.end = begin
        self.settle = SETTLE_FRAMES
        self.frames: list[str] = []
        self.refused: dict[str, str] = {}

    def at(self, seconds: float, step: Callable[[], None]) -> None:
        self.steps.append((self.begin + seconds, step))
        self.end = max(self.end, self.begin + seconds)


class _Bridge:
    """Stands between one Pygame game and the tester. All of it runs in the game's own thread."""

    def __init__(self, tester: Tester, options: dict[str, Any]) -> None:
        import pygame

        self.pygame = pygame
        self.tester = tester
        self.options: dict[str, Any] = {}
        self.now = 0.0
        self.crashed = False
        self._real_start = time.time()
        self._start = 0.0
        self._last_flip = -1.0
        self._drawn = 0
        self._waits = False
        self._over = False
        self._status: dict[str | None, str] = {}
        self._act: _Act | None = None
        self._held: set[int] = set()
        self._buttons: set[int] = set()
        self._mouse = (0, 0)
        self._mouse_moved = (0, 0)
        self._scale = 1.0
        self._timers: dict[int, tuple[Any, float, float, int]] = {}
        self._real_flip = pygame.display.flip
        self._real_update = pygame.display.update
        self._real_poll = pygame.event.poll
        self._real_set_mode = pygame.display.set_mode
        self._real_quit = pygame.quit
        self._last_picture: str | None = None
        self._opengl = False
        self.set_options(options)
        self._replace()
        atexit.register(self._program_ends)

    def set_options(self, options: dict[str, Any]) -> None:
        self.options |= options
        own = self.options.get("actions") or []
        self._actions = {action["name"]: action for action in own}
        if self.options.get("controls", True) and not self.options.get("players"):
            self._actions = {action["name"]: action for action in CONTROLS} | self._actions
        self._players: dict[str, dict[str, Any]] = self.options.get("players") or {}

    # What the game sees instead of Pygame

    def _replace(self) -> None:
        pygame = self.pygame
        pygame.time.Clock = _Clock
        if hasattr(pygame, "Clock"):
            # pygame-ce has a second name for it
            pygame.Clock = _Clock
        pygame.time.get_ticks = lambda: round(self.now * 1000)
        pygame.time.wait = pygame.time.delay = self._wait
        pygame.time.set_timer = self._set_timer
        pygame.quit = self._quit  # type: ignore[attr-defined]
        pygame.display.set_mode = self._set_mode
        pygame.display.flip = self._flip
        pygame.display.update = self._update
        pygame.event.wait = self._event_wait
        pygame.key.get_pressed = lambda: _Keys(self._held)
        pygame.key.get_mods = self._mods
        pygame.mouse.get_pos = lambda: self._mouse
        pygame.mouse.get_pressed = lambda num_buttons=3: tuple(
            i + 1 in self._buttons for i in range(num_buttons)
        )
        pygame.mouse.get_rel = self._mouse_rel
        pygame.mouse.get_focused = pygame.key.get_focused = lambda: True
        # games also measure time with Python itself
        time.time = lambda: self._real_start + self.now
        time.monotonic = time.perf_counter = lambda: self.now
        time.time_ns = lambda: int((self._real_start + self.now) * 1e9)
        time.monotonic_ns = time.perf_counter_ns = lambda: int(self.now * 1e9)
        time.sleep = lambda seconds: self.advance(float(seconds))

    def advance(self, seconds: float) -> None:
        self.now += max(0.0, seconds)
        for kind, (event, every, due, left) in list(self._timers.items()):
            while due <= self.now:
                self.pygame.event.post(event)
                due += every
                left -= 1
                if left == 0:
                    break
            if left == 0:
                del self._timers[kind]
            else:
                self._timers[kind] = (event, every, due, left)

    def _wait(self, milliseconds: int) -> int:
        self.advance(milliseconds / 1000)
        return milliseconds

    def _set_timer(self, event: Any, millis: int, loops: int = 0) -> None:
        if isinstance(event, int):
            event = self.pygame.event.Event(event)
        self._timers.pop(event.type, None)
        if millis > 0:
            every = millis / 1000
            self._timers[event.type] = (event, every, self.now + every, loops or -1)

    def _quit(self) -> None:
        # the end of the game is worth a look
        self._last_picture = self._picture() or self._last_picture
        self._real_quit()

    def _set_mode(self, size: Any = (0, 0), flags: int = 0, *more: Any, **others: Any) -> Any:
        # the surface's own flags do not tell: SDL may use OpenGL for itself
        self._opengl = bool(flags & self.pygame.OPENGL)
        return self._real_set_mode(size, flags, *more, **others)

    def _flip(self) -> None:
        self._real_flip()
        self._frame()

    def _update(self, *areas: Any) -> None:
        self._real_update(*areas)
        self._frame()

    def _event_wait(self, timeout: int = 0) -> Any:
        """A game that waits for the player draws nothing in the meantime, so this counts as a frame too."""
        self._waits = True
        until = self.now + timeout / 1000 if timeout else None
        while True:
            event = self._real_poll()
            if event.type != self.pygame.NOEVENT or (until is not None and self.now >= until):
                return event
            self._frame()

    def _mods(self) -> int:
        names = {
            "LSHIFT": "SHIFT",
            "RSHIFT": "SHIFT",
            "LCTRL": "CTRL",
            "RCTRL": "CTRL",
            "LALT": "ALT",
            "RALT": "ALT",
        }
        held = [name for name in names if getattr(self.pygame, f"K_{name}") in self._held]
        return sum(getattr(self.pygame, f"KMOD_{name}") for name in held)

    def _mouse_rel(self) -> tuple[int, int]:
        moved, self._mouse_moved = self._mouse_moved, (0, 0)
        return moved

    # What the tester sees

    def _frame(self) -> None:
        """Comes after each frame. Returns when the game shall go on."""
        if self.now == self._last_flip:
            # nothing measured time since the last frame, so a frame has its usual length
            self.advance(FRAME)
        self._last_flip = self.now
        self._drawn += 1
        if self._drawn < FIRST_FRAMES:
            return
        if self._drawn == FIRST_FRAMES:
            self._start = self.now
            self.tester.send(self._hello())
        while True:
            if self._act is not None:
                if not self._act_is_done(self._act):
                    return
                act, self._act = self._act, None
                if "together" in act.request:
                    self._answer_all(act)
                else:
                    self._answer(act.request, frames=act.frames)
            request = self.tester.receive()
            if request is None:
                self._leave()
            else:
                self._take(request)

    def _act_is_done(self, act: _Act) -> bool:
        while act.steps and act.steps[0][0] <= self.now + ROUNDING:
            act.steps.pop(0)[1]()
        wanted = int(act.request.get("frames") or 0)
        if wanted and len(act.frames) < wanted:
            length = max(act.end - act.begin, FRAME)
            if self.now + ROUNDING >= act.begin + length * len(act.frames) / wanted and (
                shot := self._picture()
            ):
                act.frames.append(shot)
        if act.steps or self.now + ROUNDING < act.end:
            return False
        if self._waits and self.pygame.event.peek():
            # this game draws a frame for each event, and has not come to the last one yet
            return False
        act.settle -= 1
        return act.settle < 0

    def _take(self, request: dict[str, Any]) -> None:
        try:
            match request.get("op"):
                case "act" if "together" in request:
                    self._begin_together(request)
                case "act":
                    act = _Act(request, self.now)
                    self._plan(act, request, request.get("player"))
                    self._begin(act)
                case "observe":
                    self._answer(request)
                case "reset" if self.options.get("reset"):
                    self._over = False
                    self._release_all()
                    self._reset(self.options["reset"], request.get("seed"))
                    self._status.clear()
                    self._start = self.now
                    self._act = _Act(request, self.now)
                case "quit":
                    self.tester.send({"id": request.get("id"), "ok": True})
                    self._leave()
                case op:
                    raise Refused(f"Unknown op: {op}")
        except Refused as refusal:
            self.tester.send(
                {"id": request.get("id"), "ok": False, "error": str(refusal) or "That is not possible."}
            )

    def _reset(self, reset: Callable[..., None], seed: Any) -> None:
        if inspect.signature(reset).parameters:
            reset(int(seed or 0))
        else:
            random.seed(int(seed or 0))
            reset()

    def _begin(self, act: _Act) -> None:
        act.steps.sort(key=lambda step: step[0])
        self._act = act
        while act.steps and act.steps[0][0] <= self.now + ROUNDING:
            act.steps.pop(0)[1]()

    def _begin_together(self, request: dict[str, Any]) -> None:
        """Everybody's keys go down in the same frame."""
        act = _Act(request, self.now)
        for player, move in request["together"].items():
            try:
                self._plan(act, move, player)
            except Refused as refusal:
                act.refused[player] = str(refusal)
        self._begin(act)

    def _offered(self, player: str | None) -> dict[str, dict[str, Any]]:
        own = self._players.get(player or "", {}).get("actions") or ()
        return self._actions | {action["name"]: action for action in own}

    def _plan(self, act: _Act, request: dict[str, Any], player: str | None) -> None:
        """Adds what a player does to an act, or refuses it."""
        actions = self._offered(player)
        action = actions.get(str(request.get("name")))
        if action is None:
            raise Refused(f"There is no action {request.get('name')}. The actions are: {', '.join(actions)}.")
        if self._over or self._status.get(player, "playing") != "playing":
            raise Refused("The game has ended.")
        given = request.get("arguments") or {}
        schema = action.get("arguments") or {}
        missing = [name for name in schema.get("required", ()) if name not in given]
        if missing:
            raise Refused(f"{action['name']} needs the argument {missing[0]}.")
        for name, value in given.items():
            choices = schema.get("properties", {}).get(name, {}).get("enum")
            if choices and value not in choices:
                raise Refused(f"{name} must be one of: {', '.join(map(str, choices))}.")
        if "do" in action:
            action["do"](given)
            act.at(action.get("seconds", 0), lambda: None)
        elif "press" in action:
            self._press(act, action["press"], action.get("seconds", DEFAULT_SECONDS["press"]))
        elif action in CONTROLS:
            seconds = float(given.get("seconds", DEFAULT_SECONDS.get(action["name"], 0)))
            self._control(act, action["name"], given, seconds)
        else:
            raise ValueError(f"the action {action['name']} has neither `press` nor `do`")

    def _control(self, act: _Act, name: str, given: dict[str, Any], seconds: float) -> None:
        button = BUTTONS[given.get("button", "left")]
        match name:
            case "press":
                self._press(act, given["keys"], seconds)
            case "wait":
                act.at(seconds, lambda: None)
            case "move_mouse":
                self._move(given["x"], given["y"])
            case "click":
                self._move(given["x"], given["y"])
                act.at(0, lambda: self._button(button, down=True))
                act.at(seconds, lambda: self._button(button, down=False))
                if given.get("double"):
                    act.at(seconds + 0.05, lambda: self._button(button, down=True))
                    act.at(seconds + 0.1, lambda: self._button(button, down=False))
            case "drag":
                x, y, to_x, to_y = (given[name] for name in ("x", "y", "to_x", "to_y"))
                self._move(x, y)
                act.at(0, lambda: self._button(button, down=True))
                parts = max(2, round(seconds / FRAME))
                for part in range(1, parts + 1):
                    share = part / parts
                    there = (x + (to_x - x) * share, y + (to_y - y) * share)
                    act.at(seconds * share, partial(self._move, *there))
                act.at(seconds + FRAME, lambda: self._button(button, down=False))
            case "scroll":
                self._move(given["x"], given["y"])
                self._wheel(round(given.get("right", 0)), -round(given.get("down", 0)))
            case "type_text":
                for i, letter in enumerate(given["text"]):
                    act.at(i * FRAME, partial(self._letter, letter))

    # The player's hands

    def _press(self, act: _Act, names: Sequence[str], seconds: float) -> None:
        keys = [self._key(name) for name in names]
        # also without a key: that is a pause
        act.at(seconds, lambda: None)
        for key in keys:
            act.at(0, partial(self._key_event, key, down=True))
        for key in reversed(keys):
            act.at(seconds, partial(self._key_event, key, down=False))

    def _key(self, name: str) -> int:
        try:
            return int(self.pygame.key.key_code(KEY_NAMES.get(name, name)))
        except ValueError:
            raise Refused(f"There is no key {name}.") from None

    def _key_event(self, key: int, *, down: bool, letter: str = "") -> None:
        pygame = self.pygame
        (self._held.add if down else self._held.discard)(key)
        if not letter and 32 <= key < 127:
            letter = chr(key).upper() if self._mods() & pygame.KMOD_SHIFT else chr(key)
        kind = pygame.KEYDOWN if down else pygame.KEYUP
        pygame.event.post(
            pygame.event.Event(kind, key=key, mod=self._mods(), unicode=letter if down else "", scancode=0)
        )
        if down and letter and letter.isprintable():
            pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text=letter))

    def _letter(self, letter: str) -> None:
        try:
            key = self._key({" ": "space", "\n": "enter"}.get(letter, letter.lower()))
        except Refused:
            key = 0
        self._key_event(key, down=True, letter="\r" if letter == "\n" else letter)
        self._key_event(key, down=False)

    def _move(self, x: float, y: float) -> None:
        there = (round(x / self._scale), round(y / self._scale))
        rel = (there[0] - self._mouse[0], there[1] - self._mouse[1])
        self._mouse = there
        self._mouse_moved = (self._mouse_moved[0] + rel[0], self._mouse_moved[1] + rel[1])
        buttons = tuple(int(i in self._buttons) for i in (1, 2, 3))
        event = self.pygame.event.Event
        self.pygame.event.post(
            event(self.pygame.MOUSEMOTION, pos=there, rel=rel, buttons=buttons, touch=False)
        )

    def _button(self, button: int, *, down: bool) -> None:
        pygame = self.pygame
        (self._buttons.add if down else self._buttons.discard)(button)
        kind = pygame.MOUSEBUTTONDOWN if down else pygame.MOUSEBUTTONUP
        pygame.event.post(pygame.event.Event(kind, pos=self._mouse, button=button, touch=False))

    def _wheel(self, x: int, y: int) -> None:
        pygame = self.pygame
        if y:
            # what games knew before Pygame 2
            for _ in range(abs(y)):
                self._button(4 if y > 0 else 5, down=True)
                self._button(4 if y > 0 else 5, down=False)
        wheel = {
            "x": x,
            "y": y,
            "precise_x": float(x),
            "precise_y": float(y),
            "flipped": False,
            "touch": False,
        }
        pygame.event.post(pygame.event.Event(pygame.MOUSEWHEEL, **wheel))

    def _release_all(self) -> None:
        for key in list(self._held):
            self._key_event(key, down=False)
        self.pygame.event.clear()

    # Answers

    def _hello(self) -> dict[str, Any]:
        can = ["seed", *(name for name in ("reset", "state") if self.options.get(name))]
        if self._picture() is not None:
            can += ["screenshot", "frames"]
        title = self.pygame.display.get_caption()[0]
        everybody = dict(self._actions)
        for player in self._players:
            everybody = self._offered(player) | everybody
        if self._players:
            can.append("together")
        hello = {
            "op": "hello",
            "protocol": PROTOCOL,
            "token": os.environ.get("PLAYTESTER_TOKEN", ""),
            "game": self.options.get("name") or title or "A Pygame game",
            "engine": f"pygame {self.pygame.version.ver}",
            "about": self.options.get("about") or "",
            "actions": self._described(everybody),
            "can": can,
        }
        return {**hello, "players": list(self._players)} if self._players else hello

    @staticmethod
    def _described(actions: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        known = ("name", "description", "arguments")
        return [{key: action[key] for key in known if key in action} for action in actions.values()]

    def _look(self, player: str | None) -> dict[str, Any]:
        observe = self._players.get(player or "", {}).get("observe") or self.options.get("observe")
        seen = observe() if observe else {}
        return {"text": seen} if isinstance(seen, str) else dict(seen)

    def _answer(self, request: dict[str, Any], frames: Sequence[str] = ()) -> None:
        player = request.get("player") or next(iter(self._players), None)
        self.tester.send({"id": request.get("id"), **self._observation(request, player, frames)})

    def _answer_all(self, act: _Act) -> None:
        answers = {
            player: {"ok": False, "error": act.refused[player]}
            if player in act.refused
            else self._observation(act.request, player, act.frames)
            for player in act.request["together"]
        }
        self.tester.send({"id": act.request.get("id"), "ok": True, "players": answers})

    def _observation(
        self, request: dict[str, Any], player: str | None, frames: Sequence[str]
    ) -> dict[str, Any]:
        answer: dict[str, Any] = {"ok": True, "status": "playing"}
        try:
            answer |= self._look(player)
            self._status[player] = answer["status"]
            if self.options.get("state"):
                answer["state"] = self.options["state"]()
        except Exception as error:  # noqa: BLE001 - whatever the game's own code raises is a finding
            answer["problems"] = [where(error)]
        answer["time"] = round(self.now - self._start, 3)
        if frames:
            answer["frames"] = list(frames)
        if request.get("screenshot") and (picture := self._picture()):
            answer["screenshot"] = picture
        if self._players:
            # the hello can hold only one list for all
            answer["actions"] = self._described(self._offered(player))
        return answer

    def _picture(self) -> str | None:
        pygame = self.pygame
        surface = pygame.display.get_surface() if pygame.display.get_init() else None
        if surface is None or self._opengl:
            return None
        width, height = surface.get_size()
        self._scale = min(1.0, LARGEST_SIDE / max(width, height))
        if self._scale < 1:
            size = (round(width * self._scale), round(height * self._scale))
            surface = pygame.transform.smoothscale(surface.convert(24), size)
        file = io.BytesIO()
        pygame.image.save(surface, file, "picture.png")
        return base64.b64encode(file.getvalue()).decode("ascii")

    # The end

    def _leave(self) -> None:
        sys.stdout.flush()
        sys.stderr.flush()
        # a game may catch SystemExit, so do not ask it
        os._exit(0)

    def _program_ends(self) -> None:
        """The game has ended by itself, as after a click on Quit. After a crash, the tester hears nothing."""
        if self.crashed or getattr(sys, "last_value", None) is not None or self._drawn < FIRST_FRAMES:
            return
        self._over = True
        over: dict[str, Any] = {"ok": True, "status": "over", "text": "The game has closed itself."}
        last_picture = self._picture() or self._last_picture
        pending = self._act.request if self._act is not None else None
        while True:
            if pending is not None:
                shown = {"screenshot": last_picture} if pending.get("screenshot") and last_picture else {}
                self.tester.send({"id": pending.get("id"), **over, **shown})
            pending = self.tester.receive()
            if pending is None or pending.get("op") == "quit":
                if pending is not None:
                    self.tester.send({"id": pending.get("id"), "ok": True})
                self._leave()
            elif pending.get("op") != "observe":
                self.tester.send({"id": pending.get("id"), "ok": False, "error": "The game has ended."})
                pending = None


_the_bridge: _Bridge | None = None


def _bridge() -> _Bridge:
    assert _the_bridge is not None
    return _the_bridge


def connect(**options: Any) -> bool:
    """See the top of this file. False if nobody tests the game."""
    global _the_bridge
    if _the_bridge is None:
        tester = connect_to_tester()
        if tester is None:
            return False
        # other programs that the game starts are not the game
        del os.environ["PLAYTESTER_ADDRESS"]
        if sys.platform.startswith("linux") and not (os.environ.keys() & {"DISPLAY", "WAYLAND_DISPLAY"}):
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        _the_bridge = _Bridge(tester, options)
        sys.exit = _exit
    else:
        _the_bridge.set_options(options)
    return True


def _exit(code: Any = None) -> NoReturn:
    """In place of sys.exit: a program that ends with an error has crashed, and nobody else would tell."""
    _bridge().crashed = code not in (None, 0)
    raise SystemExit(code)
