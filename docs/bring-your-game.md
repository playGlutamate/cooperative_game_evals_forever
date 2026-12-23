# Bring a game you already have

You have a small game in Python, and it is not made for this repository. This page puts it in, up to a task that passes `check`.
Is it made in Unity, Godot or anything else? Then rebuild one small level in Python first, which is often enough to learn what is
fun. Or drive the real program from Python, as
[Dendrology Battle](../playtest_environments/pl/playglutamate/dendrology_battle/environment/README.md) does with its Game Boy Advance ROM.

The example is a tray with two marbles: tilt it until both lie in cups. The person is called `ada`; put your own GitHub name
and game name in their place.

## Does it fit?

- **The rules stand alone**, in a class or in functions, apart from `print`, `input`, pygame or whatever else shows them. If they
  are mixed, separate them first. That is most of the work.
- **It goes turn by turn.** Nothing happens until somebody moves. A game that runs by itself needs a move that lets some time pass.
- **A move is one of a short list of names.** So a guess such as 427 becomes one move per digit. If a player clicks a cell, give
  each cell a name, such as `a1` to `c3`. The generated page and task do not know moves that carry values.
- **The rules use only Python's standard library**, because the containers have nothing else. If you need numpy, for example, add
  `RUN pip install numpy==<version>` below the first line of both `task/session/Dockerfile` and `task/verifier/Dockerfile`. Otherwise
  everything works until `check`, which then says `No module named 'numpy'`.

The game stays yours. Your code goes in under [Apache-2.0](../LICENSE), and you choose the license of your art. If the game has a
repository of its own, it [can stay there](architecture.md#games-in-their-own-repository).

## 1. Start from a game that works

```bash
uv sync
uv run python -m core.cli new ada/marble_tray
```

This makes a small game about stones, and a task on it. You will now replace the stones by your game, one file at a time.

## 2. Put your game beside it

Copy your file in as it is. Usually one thing has to change: chance. Our marble game had this line, for a bump of the table on
every fifth tilt:

```
self.bump = random.choice("NSEW")
```

The same moves must always give the same game, and a saved game must go on exactly as it would have. So make each piece of chance
from the seed and a number that the game keeps anyway:

`playtest_environments/ad/ada/marble_tray/environment/marble_tray/tray.py`

```python
"""The rules, as they were before this repository. Only `next_bump` is new."""

import random

GRID = [
    "#########",
    "#..#....#",
    "#..U#...#",
    "#.#..#..#",
    "#.U#..ba#",
    "#########",
]
WAYS = {"N": (-1, 0), "S": (1, 0), "W": (0, -1), "E": (0, 1)}


class Tray:
    def __init__(self, seed=0):
        cells = [(r, c, what) for r, row in enumerate(GRID) for c, what in enumerate(row)]
        self.walls = {(r, c) for r, c, what in cells if what == "#"}
        self.cups = {(r, c) for r, c, what in cells if what == "U"}
        self.balls = {what: (r, c) for r, c, what in cells if what in "ab"}
        self.seed = seed
        self.tilts = 0
        self.bump = self.next_bump()

    def next_bump(self):
        return random.Random(f"{self.seed}/{self.tilts}").choice("NSEW")

    def tilt(self, way):
        self.tilts += 1
        if self.tilts % 5 == 0:  # Somebody bumps the table, and your tilt is lost.
            way = self.bump
            self.bump = self.next_bump()
        dr, dc = WAYS[way]
        # The marble that is furthest along rolls first.
        for name in sorted(self.balls, key=lambda n: -(self.balls[n][0] * dr + self.balls[n][1] * dc)):
            r, c = self.balls[name]
            while (r + dr, c + dc) not in self.walls | set(self.balls.values()):
                r, c = r + dr, c + dc
                self.balls[name] = (r, c)
                if (r, c) in self.cups:
                    break

    def done(self):
        return set(self.balls.values()) == self.cups
```

## 3. Write the adapter

`env.py` translates between your game and ours. It has no rules of its own.

`playtest_environments/ad/ada/marble_tray/environment/marble_tray/env.py`

```python
"""Marble tray, as this repository needs it. The rules are in tray.py."""

from __future__ import annotations

import io

from interfaces import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject

from .tray import Tray

WAYS = {"up": "N", "down": "S", "left": "W", "right": "E"}
TILE = 48


class MarbleTray(GameEnvironment):
    def __init__(self) -> None:
        self.reset()

    def reset(self, seed: int = 0) -> JsonObject:
        self._tray = Tray(seed)
        return self.state()

    def step(self, action: Action) -> StepResult:
        if action.name not in WAYS:
            raise ValueError(f"unknown action {action.name!r}")
        before = dict(self._tray.balls)
        if self.status() is Status.PLAYING:
            self._tray.tilt(WAYS[action.name])
        return StepResult(self.state(), self.status(), self._tray.balls != before)

    def state(self) -> JsonObject:
        tray = self._tray
        return {
            "marbles": {name: list(place) for name, place in tray.balls.items()},
            "tilts": tray.tilts,
            "bump": tray.bump,
            "seed": tray.seed,
        }

    def load_state(self, state: JsonObject) -> None:
        self._tray = Tray(state["seed"])
        self._tray.balls = {name: tuple(place) for name, place in state["marbles"].items()}
        self._tray.tilts, self._tray.bump = state["tilts"], state["bump"]

    def status(self) -> Status:
        return Status.WON if self._tray.done() else Status.PLAYING

    def action_names(self) -> tuple[str, ...]:
        return tuple(WAYS)

    def render_png(self) -> bytes:
        # Imported here, so that containers can play without Pillow.
        from PIL import Image, ImageDraw

        picture = Image.new("RGB", (9 * TILE, 6 * TILE), "#c99a66")
        draw = ImageDraw.Draw(picture)
        for r, c in self._tray.walls:
            draw.rectangle((c * TILE, r * TILE, (c + 1) * TILE, (r + 1) * TILE), "#6b4423")
        for r, c in self._tray.cups:
            draw.ellipse((c * TILE + 3, r * TILE + 3, (c + 1) * TILE - 3, (r + 1) * TILE - 3), "#3d2614")
        for name, colour in (("a", "#4fb3ff"), ("b", "#ff7a59")):
            r, c = self._tray.balls[name]
            draw.ellipse((c * TILE + 9, r * TILE + 9, (c + 1) * TILE - 9, (r + 1) * TILE - 9), colour)
        out = io.BytesIO()
        picture.save(out, "PNG")
        return out.getvalue()
```

If your game can be lost, `status` also has to return `Status.LOST` when it is over and not won. Ours cannot.

`render_png` can wait. Without it there are no replays to watch, and the page shows you the whole state in words, secrets included.

Now ask whether the game keeps its promises:

```bash
uv run python -m core.cli probe marble_tray
```

You should see two lines that start with `ok`. If not, the line says which field went wrong and after how many actions. With the old
`random.choice`, it says that `'bump'` differs. `probe` tries many saves, but cannot promise to find every mistake.

## 4. Replace what still talks about stones

Four more files know the old game, so until you have changed them `pytest` and `check` fail. First its test. Keep the first check and write what must be true of yours:

`playtest_environments/ad/ada/marble_tray/environment/tests/test_marble_tray.py`

```python
from pathlib import Path

from marble_tray.env import MarbleTray

from core.probes import probe_environment
from interfaces import Action


def test_it_is_deterministic_and_resumes():
    checks = probe_environment(Path(__file__).resolve().parent.parent)
    assert all(check.passed for check in checks), checks


def test_two_marbles_never_share_a_place():
    game = MarbleTray()
    for name in ("left", "up", "right", "down") * 10:
        marbles = game.step(Action(name)).state["marbles"]
        assert marbles["a"] != marbles["b"]
```

Then the partial credit, for attempts that do not win. Doing nothing must be worth 0:

In `playtest_environments/ad/ada/marble_tray/derived_tasks/win_marble_tray/task/shared/win_marble_tray_rules.py`, change this:

```python
    return float(state["found"]) / 3
```

to this:

```python
    cups = ([2, 3], [4, 2])
    return sum(place in cups for place in state["marbles"].values()) / 2
```

Then the prompt. Say as much or as little about the rules as you like: what you leave out, the agent has to discover.

In `playtest_environments/ad/ada/marble_tray/derived_tasks/win_marble_tray/task/instruction.md`, change this:

```
Win a small game.
```

to this:

```
Win a small game. Two marbles lie on a tray, and you tilt it. Places are [row, column] from the top left.
```

The solution comes in step 6.

## 5. Hide what a player should not see

`state()` holds everything, and the generated session shows all of it to the agent. If your game has secrets, such as a hidden
card or the next bump of the table, take them out of what is shown. They stay in `state()`, where saving needs them.

In `playtest_environments/ad/ada/marble_tray/derived_tasks/win_marble_tray/task/session/win_marble_tray_session.py`, change this:

```python
        return f"{json.dumps(self._game.state())}\nThe game is {self._game.status()}. Actions left: {left}."
```

to this:

```python
        shown = {name: value for name, value in self._game.state().items() if name not in ("bump", "seed")}
        return f"{json.dumps(shown)}\nThe game is {self._game.status()}. Actions left: {left}."
```

## 6. Win it once

A task needs one solution, to show that it can be won. Play until you win:

```
uv run python -m core.cli play marble_tray
```

Under the game, the page then shows your moves the way `actions.json` wants them. Copy them:

`playtest_environments/ad/ada/marble_tray/derived_tasks/win_marble_tray/task/solution/actions.json`

```json
[{"player":0,"tool":"act","arguments":{"actions":["left","up","left","up","up","left","up","left","down","up","right","up","right","down","up","right"]}}]
```

If you cannot win, perhaps nobody can. Ours could not be won at first, and we had to change the level.

## 7. Prove that it works

```bash
uv run ruff format playtest_environments/ad/ada
uv run ruff check playtest_environments/ad/ada
uv run pytest playtest_environments/ad/ada/marble_tray
uv run python -m core.cli check win_marble_tray
```

`ruff` tidies your files and finds common mistakes. `check` needs Docker. You should see two lines that start with `ok`: the solution passes, and an empty attempt fails.

Two files still describe the stones: `environment/README.md`, and `description` in `environment/environment.toml`. Write there what your
game is, and in the README who made its art and under which license.

From here it is the same as for any game: go on with [step 8 of your first task](first-task.md#8-get-your-note), and have an agent
tell you what it thinks of it.
