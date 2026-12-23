# Put your first game up

You will build a small game from an empty folder, play it in your browser, and turn it into a task that an AI agent can
attempt and nobody can fake. It is eleven files, most of them short, and all of them are on this page.

![A fox slides across a frozen lake, gathers three fireflies and reaches its den](media/first-game/ice_fox.gif)

*Ice Fox, the game on this page, won in the fewest moves possible.*

You need [uv](https://docs.astral.sh/uv/), and Docker from step 7. Nothing here costs money, except step 8, which is optional
and runs a model on your own account.

Games here are written in Python. If yours is made in Unity, Godot or anything else, rebuild one small level, which is
often enough to learn what is fun. Or drive the real program from Python, as
[Dendrology Battle](../playtest_environments/pl/playglutamate/dendrology_battle/environment/README.md) does with its Game Boy
Advance ROM.

**Type it or skip ahead.** The page calls you `ada`. This writes all eleven files under your own GitHub name, so you can
read along and change things:

```bash
uv sync --all-extras
uv run python docs/first-game/follow.py ada
```

It prints where the files are. If you would rather make each file yourself, skip the second command. Every path below
starts in the root of the repository, and `ad` is the first two letters of the name.

## The plan

![Three boxes: the model calls tools, the game answers from a container without a network, and a separate grader replays the moves](media/first-game/attempt.svg)

The agent never touches your game. It calls tools, and your game answers from inside a container. When it stops, only its
list of moves goes to the grader, which plays them again from the start. Saying "I won" is worth nothing.

So you write three things: a **game**, a **session** that lets an agent play it, and a **grader** that replays it.

## 1. The rules

The fox slides until something stops it. It has to pass over three fireflies, then reach its den, and stay out of the
water. Dawn comes after 60 moves.

First, say what the game is.

`playtest_environments/ad/ada/ice_fox/environment/environment.toml`

```toml
schema = "cge-environment/1"
id = "ada/ice_fox"
version = "1.0.0"
title = "Ice Fox"
description = "Slide over a frozen lake, gather three fireflies, and go home before dawn."
author = "ada"
entrypoint = "ice_fox:IceFox"
controls = ["keyboard"]
code_license = "Apache-2.0"
art_license = "Apache-2.0"
```

`entrypoint` is the Python module and the class in it. Here is that class, with the level drawn as text at the top.

`playtest_environments/ad/ada/ice_fox/environment/ice_fox.py`

```python
"""Ice Fox: slide over a frozen lake, gather three fireflies, and go home before dawn."""

from __future__ import annotations

from interfaces import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

# F fox, * firefly, o rock, ~ open water, D den, . ice
LEVEL = """
~.....o..
..~.....o
.o...o...
...*.....
..o.F...D
*..*.o...
""".split()
WIDTH, HEIGHT = len(LEVEL[0]), len(LEVEL)
DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
DAWN = 60


def find(symbol: str) -> list[list[int]]:
    return [[x, y] for y, row in enumerate(LEVEL) for x, cell in enumerate(row) if cell == symbol]


class IceFox(GameEnvironment):
    def __init__(self) -> None:
        self.reset()

    def reset(self, seed: int = 0) -> JsonObject:
        # One fixed level, so there is no chance in it and the seed changes nothing.
        self._moves = 0
        self._start()
        return self.state()

    def _start(self) -> None:
        self._fox = self._from = find("F")[0]
        self._fireflies = find("*")

    def step(self, action: Action) -> StepResult:
        if action.name not in self.action_names():
            raise ValueError(f"unknown action {action.name!r}")
        before = (self._fox, self._fireflies)
        if self.status() is not Status.WON and self._moves < DAWN:
            if action.name == "restart":
                self._moves += 1
                self._start()
            elif self.status() is Status.PLAYING:
                self._moves += 1
                self._slide(*DIRECTIONS[action.name])
        return StepResult(self.state(), self.status(), before != (self._fox, self._fireflies))

    def _slide(self, dx: int, dy: int) -> None:
        """The heart of the game: the fox cannot stop until something stops it."""
        self._from = self._fox
        while True:
            x, y = self._fox[0] + dx, self._fox[1] + dy
            if not (0 <= x < WIDTH and 0 <= y < HEIGHT) or LEVEL[y][x] == "o":
                return
            self._fox = [x, y]
            self._fireflies = [f for f in self._fireflies if f != self._fox]
            if LEVEL[y][x] == "~" or (LEVEL[y][x] == "D" and not self._fireflies):
                return

    def status(self) -> Status:
        under = LEVEL[self._fox[1]][self._fox[0]]
        if under == "D" and not self._fireflies:
            return Status.WON
        return Status.LOST if under == "~" or self._moves >= DAWN else Status.PLAYING

    def state(self) -> JsonObject:
        return {"fox": self._fox, "from": self._from, "fireflies": self._fireflies, "moves": self._moves}

    def load_state(self, state: JsonObject) -> None:
        self._fox, self._from = state["fox"], state["from"]
        self._fireflies, self._moves = state["fireflies"], state["moves"]

    def action_names(self) -> tuple[str, ...]:
        return (*DIRECTIONS, "restart")

    def text(self) -> str:
        """The board in letters, for an agent that plays without pictures."""
        rows = [[cell if cell in "o~D" else "." for cell in row] for row in LEVEL]
        for x, y in self._fireflies:
            rows[y][x] = "*"
        rows[self._fox[1]][self._fox[0]] = "F"
        return "\n".join(" ".join(row) for row in rows)

    def render_png(self) -> bytes:
        # Imported here, so that the containers can play without Pillow.
        from ice_fox_picture import paint

        return paint(self.state())
```

Every game here keeps three promises:

- **The same moves always give the same game.** If you want chance, take it from `random.Random(seed)`. Never look at
  the clock.
- **`state()` holds everything.** Loading a state and playing on must go exactly as if you had never stopped.
- **No screen is needed.** The rules know nothing about pictures, so they run in a bare container.

## 2. The picture

People decide in a second whether a game looks fun, so give yours a face. This one draws everything from ellipses and
polygons, so there is no art to license.

<details>
<summary>The painter, 100 lines. Open it if you are making the files yourself.</summary>

`playtest_environments/ad/ada/ice_fox/environment/ice_fox_picture.py`

```python
"""Paints one state of Ice Fox. Every shape is drawn here, so there are no art files to license."""

from __future__ import annotations

import io

from ice_fox import DAWN, HEIGHT, LEVEL, WIDTH, find
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from interfaces.serialization import JsonObject

TILE = 128  # painted at twice the size, then shrunk, which makes the edges smooth
NIGHT, MORNING = (24, 44, 84), (214, 140, 128)
SNOW, SHADOW, FUR, CREAM, DARK, LAMP = "#eef5ff", "#00000040", "#e0702a", "#fff4e6", "#231a2e", "#ffc861"


class Brush:
    """Draws inside one tile. Positions and sizes are in percent of the tile."""

    def __init__(self, picture: Image.Image, x: float, y: float) -> None:
        self._draw, self._x, self._y = ImageDraw.Draw(picture, "RGBA"), x, y

    def _at(self, x: float, y: float) -> tuple[float, float]:
        return (self._x + x / 100) * TILE, (self._y + y / 100) * TILE

    def oval(self, x: float, y: float, width: float, height: float, colour: str) -> None:
        self._draw.ellipse([self._at(x - width, y - height), self._at(x + width, y + height)], colour)

    def shape(self, points: str, colour: str) -> None:
        pairs = [point.split(",") for point in points.split()]
        self._draw.polygon([self._at(float(x), float(y)) for x, y in pairs], colour)


def paint(state: JsonObject) -> bytes:
    late = (state["moves"] / DAWN) ** 2
    sky = tuple(round(a + (b - a) * late) for a, b in zip(NIGHT, MORNING, strict=True))
    picture = Image.new("RGB", (WIDTH * TILE, HEIGHT * TILE), sky)
    is_open = not state["fireflies"]
    for y, row in enumerate(LEVEL):
        for x, cell in enumerate(row):
            paint_tile(Brush(picture, x, y), cell, is_light=(x + y) % 2 == 1, is_open=is_open)

    # Light is added to what is already there, so it falls on the ice and the rocks.
    glow = Image.new("RGB", picture.size)
    for x, y in [*state["fireflies"], *(find("D") if is_open else [])]:
        Brush(glow, x, y).oval(50, 50, 45, 45, "#c9931f")
    picture = ImageChops.add(picture, glow.filter(ImageFilter.GaussianBlur(TILE / 5)))
    for x, y in state["fireflies"]:
        Brush(picture, x, y).oval(50, 50, 10, 10, "#fff3b0")
    paint_trail(picture, state["from"], state["fox"])
    paint_fox(Brush(picture, *state["fox"]))

    out = io.BytesIO()
    picture.resize((WIDTH * TILE // 2, HEIGHT * TILE // 2), Image.Resampling.LANCZOS).save(out, "PNG")
    return out.getvalue()


def paint_tile(brush: Brush, cell: str, *, is_light: bool, is_open: bool) -> None:
    if is_light:
        brush.shape("0,0 100,0 100,100 0,100", "#ffffff0b")
    brush.shape("20,64 48,46 22,67", "#ffffff28")
    match cell:
        case "o":
            brush.oval(50, 80, 44, 14, SHADOW)
            brush.shape("8,80 24,30 55,12 84,36 93,80", "#5d6c8c")
            brush.shape("55,12 84,36 93,80 60,80", "#46536f")
            brush.shape("20,42 24,30 55,12 84,36 68,36 52,28 36,44", SNOW)
        case "~":
            brush.oval(50, 50, 48, 42, "#c4e3f5")
            brush.oval(50, 53, 42, 35, "#071226")
            brush.oval(42, 45, 14, 3, "#ffffff40")
        case "D":
            brush.oval(50, 55, 47, 43, SNOW)
            brush.oval(50, 66, 27, 30, LAMP if is_open else DARK)


def paint_trail(picture: Image.Image, start: list[int], end: list[int]) -> None:
    dots = round(4 * (abs(end[0] - start[0]) + abs(end[1] - start[1])))
    for i in range(dots):
        x, y = (a + (b - a) * i / dots for a, b in zip(start, end, strict=True))
        Brush(picture, x, y).oval(50, 72, 5, 4, "#ffffff70")


def paint_fox(brush: Brush) -> None:
    brush.oval(50, 84, 34, 10, SHADOW)
    brush.oval(80, 62, 14, 22, FUR)
    brush.oval(83, 46, 9, 10, CREAM)
    brush.oval(50, 68, 24, 20, FUR)
    brush.shape("22,6 20,42 46,30", FUR)
    brush.shape("78,6 80,42 54,30", FUR)
    brush.shape("26,15 26,32 38,28", DARK)
    brush.shape("74,15 74,32 62,28", DARK)
    brush.shape("18,38 50,24 82,38 50,76", "#f58a3c")
    brush.shape("18,38 42,52 50,76", CREAM)
    brush.shape("82,38 58,52 50,76", CREAM)
    brush.oval(37, 45, 3.5, 4.5, DARK)
    brush.oval(63, 45, 3.5, 4.5, DARK)
    brush.oval(50, 73, 4.5, 3.5, DARK)
```

</details>

![The same lake four times: at the start, after the first slide, with every firefly gathered and the den lit, and at dawn](media/first-game/states.png)

*One function, four states: the start, one slide, all three fireflies gathered, and dawn. The dots show the last slide,
the den lights up when it opens, and the sky warms as time runs out.*

## 3. Play it

Playing your own game is the best test there is. This small server shows the picture and sends your arrow keys to the game.

`playtest_environments/ad/ada/ice_fox/environment/play.py`

```python
"""Play Ice Fox in the browser: `uv run python <path to this file>`."""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ENVIRONMENT = Path(__file__).resolve().parent
REPOSITORY = next(p for p in ENVIRONMENT.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(ENVIRONMENT), str(REPOSITORY)]

from ice_fox import IceFox  # noqa: E402

from interfaces import Action, Replay, ReplayStep, Status  # noqa: E402

PAGE = """<!doctype html><meta charset="utf-8"><title>Ice Fox</title>
<style>
  body { background: #0b1428; color: #dce8ff; font: 18px system-ui; text-align: center }
  img { height: min(74vh, 62vw); border-radius: 14px }
</style>
<h1>Ice Fox</h1><img src="/picture"><p id="say">Arrow keys to slide, R to start over.</p>
<script>
  const keys = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", r: "restart" }
  addEventListener("keydown", async (event) => {
    if (!keys[event.key]) return
    event.preventDefault()
    const reply = await fetch("/" + keys[event.key], { method: "POST" })
    document.querySelector("#say").textContent = await reply.text()
    document.querySelector("img").src = "/picture?" + Date.now()
  })
</script>"""
SAY = {
    Status.PLAYING: "Move {moves} of 60.",
    Status.WON: "Home in {moves} moves! Saved in runs/ice_fox.json. R to play again.",
    Status.LOST: "Splash, or dawn. R to start over.",
}

game = IceFox()
start, steps = game.state(), []


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.startswith("/picture"):
            self.answer(game.render_png(), "image/png")
        else:
            self.answer(PAGE.encode(), "text/html")

    def do_POST(self) -> None:
        name = self.path[1:]
        if name == "restart":  # A new night. In the task, the clock keeps running instead.
            game.reset()
            steps.clear()
        elif name in game.action_names() and game.status() is Status.PLAYING:
            result = game.step(Action(name))
            steps.append(ReplayStep(Action(name), result.state))
            if result.status is Status.WON:
                save()
        self.answer(SAY[game.status()].format(**game.state()).encode(), "text/plain")

    def answer(self, body: bytes, kind: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Every key press would print a line."""


def save() -> None:
    replay = Replay("ada/ice_fox", "1.0.0", start, tuple(steps), game.status())
    (REPOSITORY / "runs").mkdir(exist_ok=True)
    (REPOSITORY / "runs" / "ice_fox.json").write_text(json.dumps(replay.to_json()), encoding="utf-8")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"http://127.0.0.1:{port}  (Ctrl+C to stop)", flush=True)
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
```

```bash
uv run python playtest_environments/ad/ada/ice_fox/environment/play.py
```

Open http://127.0.0.1:8000 and get the fox home. It is harder than it looks.

When you win, your game is saved. Turn it into a GIF and show somebody:

```bash
uv run python -m core.cli replay runs/ice_fox.json --gif runs/ice_fox.gif
```

Then let the machine check the first two promises, with 200 random moves:

```bash
uv run python -m core.cli probe --no-docker
```

Look for these lines. If another game says it cannot be loaded, it needs a setup step of its own; yours is fine.

```
ad/ada/ice_fox
ok   same actions give the same states
ok   a saved state resumes exactly
```

## 4. The challenge

A game becomes a task when you decide what the agent is told. We say what it can do and hide how the ice works, so the
task measures whether it can find out.

`playtest_environments/ad/ada/ice_fox/derived_tasks/find_the_den/task/task.toml`

```toml
schema = "cge-task/1"
id = "ada/ice_fox/find_the_den"
version = "1.0.0"
title = "Get a fox home over ice, without being told how the ice works"
kind = "session"
capabilities = ["interactive_rule_discovery"]

[agent]
players = 1
max_turns = 80
timeout_sec = 1800

[verifier]
timeout_sec = 60
```

`playtest_environments/ad/ada/ice_fox/derived_tasks/find_the_den/task/instruction.md`

```markdown
Win a small puzzle game. Nobody will explain the rules: working them out by playing is part of the task.

- `look` shows the board and is free. `move` plays one move and shows the board after it.
- The moves are `up`, `down`, `left`, `right` and `restart`.
- You have 60 moves in total. `restart` puts the board back, costs a move, and works after a loss.

You succeed if the game says you won. When you have won or run out of moves, finish with a short note to the game's
author: what was fun, what was confusing, and what you now think the rules are.
```

That last note is why you are here. It is feedback on your game from someone who has never seen it.

## 5. The session

This is what the agent talks to. It offers two tools and writes down every move that was really played. A bad call gets
an error message back and never crashes the game.

`playtest_environments/ad/ada/ice_fox/derived_tasks/find_the_den/task/session/fox_session.py`

```python
"""The live game. Its messages say what is on the board, and never why something happened."""

from __future__ import annotations

from ice_fox import DAWN, IceFox

from core.session import GameSession, serve
from interfaces import Action, Status, TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

LEGEND = "F = you (a fox), * = a firefly, o = a rock, ~ = open water, D = a den, . = ice"
SAY = {Status.PLAYING: "The game is still going.", Status.WON: "You won!", Status.LOST: "You lost."}


def text(message: str, *, is_error: bool = False) -> ToolResult:
    return ToolResult((TextContent(message),), is_error=is_error)


class FoxSession(GameSession):
    def __init__(self) -> None:
        self._game = IceFox()
        self._moves: list[str] = []

    def tools(self) -> list[ToolSpec]:
        names = list(self._game.action_names())
        move = {"type": "object", "properties": {"move": {"enum": names}}, "required": ["move"]}
        return [
            ToolSpec("look", "Show the board. Free.", {"type": "object", "properties": {}}),
            ToolSpec("move", "Play one move and show the board after it.", move),
        ]

    def call(self, call: ToolCall) -> ToolResult:
        match call.tool:
            case "look":
                return self._board()
            case "move":
                return self._move(call.arguments.get("move"))
            case other:
                return text(f"There is no tool called {other!r}.", is_error=True)

    def _move(self, name: object) -> ToolResult:
        if name not in self._game.action_names():
            return text(f"The moves are {', '.join(self._game.action_names())}.", is_error=True)
        if self._game.status() is Status.WON or len(self._moves) >= DAWN:
            return text("The game is over. Nothing was played.")
        if self._game.status() is Status.LOST and name != "restart":
            return text("You lost, so only `restart` works. Nothing was played.")
        self._game.step(Action(str(name)))
        self._moves.append(str(name))
        return self._board()

    def _board(self) -> ToolResult:
        left = DAWN - len(self._moves)
        return text(f"{self._game.text()}\n\n{LEGEND}\n{SAY[self._game.status()]} Moves left: {left}.")

    def export(self) -> JsonObject:
        return {"moves": self._moves}


if __name__ == "__main__":
    serve(FoxSession())
```

Its container holds only what it needs. The build starts in the root of the repository, so paths are written in full.

`playtest_environments/ad/ada/ice_fox/derived_tasks/find_the_den/task/session/Dockerfile`

```dockerfile
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY core/__init__.py core/session.py core/
COPY playtest_environments/ad/ada/ice_fox/environment/ice_fox.py ./
COPY playtest_environments/ad/ada/ice_fox/derived_tasks/find_the_den/task/session/fox_session.py ./
USER nobody
CMD ["python", "fox_session.py"]
```

## 6. The grader

The grader gets the list of moves and nothing else it should believe. It plays them on its own copy of the game. Whatever
arrives, even garbage, it must answer with a verdict.

`playtest_environments/ad/ada/ice_fox/derived_tasks/find_the_den/task/verifier/fox_verify.py`

```python
"""Plays the recorded moves again from the start. Only this replay decides who won."""

from __future__ import annotations

import json
from pathlib import Path

from ice_fox import DAWN, IceFox

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")


def read_moves(path: Path) -> list[str] | None:
    """None if this is not something the session could have written."""
    try:
        moves = json.loads(path.read_bytes())["moves"]
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None
    if not isinstance(moves, list) or len(moves) > DAWN:
        return None
    return moves if all(move in IceFox().action_names() for move in moves) else None


def grade(path: Path) -> tuple[Verdict, Replay | None]:
    moves = read_moves(path)
    if moves is None:
        return Verdict(passed=False, reward=0.0, summary="not a valid list of moves"), None
    game = IceFox()
    start = game.state()
    steps = [ReplayStep(Action(move), game.step(Action(move)).state) for move in moves]
    won = game.status() is Status.WON
    total = len(start["fireflies"])
    best = total - min(len(state["fireflies"]) for state in (start, *(step.state for step in steps)))
    summary = f"won in {len(steps)} moves" if won else f"not home, {best} of {total} fireflies at best"
    verdict = Verdict(
        passed=won,
        # All the fireflies without the den is not a win, so partial credit stays below 1.
        reward=1.0 if won else round(best / (total + 1), 3),
        summary=summary,
        checks=(Check("the fox is home", passed=won, detail=summary),),
        metrics={"moves": len(steps), "fireflies": best},
    )
    return verdict, Replay("ada/ice_fox", "1.0.0", start, tuple(steps), game.status())


if __name__ == "__main__":
    verdict, replay = grade(SUBMISSION)
    if replay is not None:
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")
```

`playtest_environments/ad/ada/ice_fox/derived_tasks/find_the_den/task/verifier/Dockerfile`

```dockerfile
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/ad/ada/ice_fox/environment/ice_fox.py ./
COPY playtest_environments/ad/ada/ice_fox/derived_tasks/find_the_den/task/verifier/fox_verify.py ./
CMD ["python", "fox_verify.py"]
```

## 7. Prove it

Give one solution, written as the tool calls an agent would make. It shows that the task can be won.

`playtest_environments/ad/ada/ice_fox/derived_tasks/find_the_den/task/solution/actions.json`

```json
[
  {"tool": "move", "arguments": {"move": "left"}},
  {"tool": "move", "arguments": {"move": "up"}},
  {"tool": "move", "arguments": {"move": "down"}},
  {"tool": "move", "arguments": {"move": "left"}},
  {"tool": "move", "arguments": {"move": "right"}},
  {"tool": "move", "arguments": {"move": "up"}},
  {"tool": "move", "arguments": {"move": "right"}},
  {"tool": "move", "arguments": {"move": "down"}},
  {"tool": "move", "arguments": {"move": "right"}},
  {"tool": "move", "arguments": {"move": "down"}},
  {"tool": "move", "arguments": {"move": "right"}},
  {"tool": "move", "arguments": {"move": "up"}}
]
```

Now run the real thing, containers and all. The first time takes a minute or two while they are built.

```bash
uv run python -m core.cli check ada/ice_fox/find_the_den
```

```
ok   find_the_den: reference solution passes won in 12 moves
ok   find_the_den: empty attempt fails not home, 0 of 3 fireflies at best
```

Two `ok` lines, and it is a real task: it can be won, and doing nothing does not win it.

## 8. Get your note

This is what you came for: somebody who has never seen your game plays it and tells you what it was like. It is optional,
and a pull request does not need it.

**It runs a model on your own account and uses your plan or credits.** You need Docker and a logged-in
[Claude Code](https://code.claude.com).

```bash
uv run python -m core.cli run ada/ice_fox/find_the_den --model claude-haiku-5-5
```

When the agent is done, this prints whether it won and, on the last line, a folder in `runs/`. Open that folder:

```bash
uv run python -m core.cli replay <the folder it printed>
```

You can watch every move, and the note is on the same page. [What agents said](playtest-notes.md) has notes about other
games. Read yours like one from any playtester: where the agent was confused matters more than whether it won, and it can
be wrong about your game.

Nothing is published unless you do it. To share an attempt, add `--post` to the `run` command and read
[Rollouts](rollouts.md) first.

## 9. Make it yours

Change one thing at a time and run `check` after each. Some ideas, from small to large:

- **Draw your own lake.** Edit `LEVEL`. Your old solution will fail, so win the new one and write down your moves.
- **Add a rule.** Thin ice that holds the fox only once. Remember that whatever it changes has to be in `state()`.
- **Hide less, or more.** Tell the agent the rules and it becomes a planning task. Return pictures instead of letters
  and it becomes a test of eyesight.
- **Bring your own game.** Keep the shape of these files and replace the fox.

## 10. Open the pull request

Ice Fox itself is taken, so send in a game of your own, and delete the fox's folder if you only came to learn. Before you
open the pull request:

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -n auto
uv run python -m core.cli check <your task>
```

Saved games in `runs/` stay on your machine, because git ignores that folder.

Add a `README.md` beside `environment.toml` that says how to play and who made the art, and one beside `task/` that says
what the task measures. [CONTRIBUTING](../CONTRIBUTING.md) has the rules, and [authoring tasks](authoring-tasks.md)
covers teams, opponents, and tasks where the agent gets a shell.
