# Your first task

From "I have a small game idea" to a task that passes `check`. It takes nine small steps. Do them in order, and compare what
you see with what is written here. You need [uv](https://docs.astral.sh/uv/), and Docker for steps 7 and 8.

The example is a walk by candle light: step on three stones before the candle burns out. The person is called `ada` and the
game `candle_walk`. Put your own GitHub name and game name in their place, everywhere.

A test follows this page to the letter, so what it says works.

Have a small Python game already? [Bring it](bring-your-game.md) instead.

This is the quick route: a command writes a game that already works, and you change it. To see how every file works, build one by
hand afterwards in [put your first game up](first-game.md).

## 1. Set up

Run this in the root of the repository:

```bash
uv sync
uv run python -m core.cli doctor check
```

You should see `Play and watch games: ready` and `Test tasks: ready`. If it says `Test tasks: not yet`, you can still do
everything up to step 6.

## 2. Create a game that already works

```bash
uv run python -m core.cli new ada/candle_walk
uv run python -m core.cli play candle_walk --moves RD
```

You should see two lines that start with `Created`, and then one line of JSON with `"found": 1`. In this small game you step on
the stones 1, 2 and 3 in order. Everything you will change is in `playtest_environments/ad/ada/candle_walk/`.

To play it in the browser, run `uv run python -m core.cli play candle_walk`. That keeps running until you press Ctrl+C.

## 3. Add your own rule

The candle lasts for 25 moves. When it is out, the game is lost.

In `playtest_environments/ad/ada/candle_walk/environment/candle_walk/env.py`, change this:

```python
START = (3, 2)
```

to this:

```python
START = (3, 2)
CANDLE = 25
```

In `playtest_environments/ad/ada/candle_walk/environment/candle_walk/env.py`, change this:

```python
        return Status.WON if self._found == STONES else Status.PLAYING
```

to this:

```python
        if self._found == STONES:
            return Status.WON
        return Status.LOST if self._moves >= CANDLE else Status.PLAYING
```

Three laws hold for every game, and the tests check the first two:

- The same seed and the same actions always give the same game. Take all chance from the seed, and never look at the clock.
- `state()` holds everything. If your rule needs to remember something new, add it to `state()` and to `load_state()`. The
  candle does not, because the moves are already there.
- Someone can win it. The farthest walk here is 25 moves, so the candle is always long enough.

## 4. Test the rule

Add this to the end of `playtest_environments/ad/ada/candle_walk/environment/tests/test_candle_walk.py`:

```python
def test_the_candle_burns_out():
    game = CandleWalk()
    for _ in range(25):
        assert game.status() is Status.PLAYING
        game.step(Action("up"))
    assert game.status() is Status.LOST
```

```bash
uv run pytest playtest_environments/ad/ada/candle_walk
```

The last line should end with `passed`, and should not have the word `failed`.

## 5. Tell the agent

An agent sees only the prompt and what the tools return. If a rule is not in the prompt, finding it is part of the task: decide
which you want. Here we tell it.

In `playtest_environments/ad/ada/candle_walk/derived_tasks/win_candle_walk/task/instruction.md`, change this:

```
Win a small game.
```

to this:

```
Win a small game. Step on the stones 1, 2 and 3, in that order. `stones` lists where they are, as [column, row] from the top
left. Your candle lasts for 25 moves, and when it is out you have lost.
```

## 6. Check the solution and the partial credit

Two files next to the prompt decide what an attempt is worth:

- `solution/actions.json` is a solution, and must win. The one you have takes 11 moves, so it still works. If your rule breaks
  it, find new moves with `play candle_walk --moves` and write them there.
- `shared/win_candle_walk_rules.py` has `progress`, which says how far an attempt came that did not win. Here it is the share
  of stones found. Keep it honest: doing nothing must be worth 0.

## 7. Prove that it works

This needs Docker. The first time takes a few minutes, while the containers are built:

```bash
uv run python -m core.cli check win_candle_walk
```

You should see two lines that start with `ok`: the reference solution passes, and an empty attempt fails.

## 8. Get your note

This is what you came for: somebody who has never seen your game plays it and tells you what it was like. It is optional,
and a pull request does not need it.

**It runs a model on your own account and uses your plan or credits.** You need Docker and a logged-in
[Claude Code](https://code.claude.com).

```bash
uv sync --all-extras    # once: adds the Claude runner, about 160 MB
uv run python -m core.cli run win_candle_walk --model claude-haiku-5-5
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

## 9. Before you share it

```bash
uv run ruff format .
uv run ruff check .
uv sync --all-extras    # mypy also reads the code that runs models
uv run mypy
uv run python -m core.cli probe candle_walk
```

The first command tidies your files. Then you should see `All checks passed!`, `Success: no issues found`, and under your game's
name two lines that start with `ok`.

Then write down in the two `README.md` files what your game is and what the task measures, and say who made the art and under
which license. If you like, add two pictures for `core.cli gallery`: `poster.jpg` in your game's folder, and `picture.jpg` beside
the task's `README.md`, never inside `task/`. [CONTRIBUTING](../CONTRIBUTING.md) has the rules for a pull request, and
[authoring tasks](authoring-tasks.md) explains teams, opponents, tasks with a shell, and graders.

To see how every file works, build one by hand: [Put your first game up](first-game.md).
