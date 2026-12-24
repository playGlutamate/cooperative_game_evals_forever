# A game that is a class in Python

You write no adapter. In your game's folder:

```bash
uv add --dev "cooperative-game-evals-forever @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
uv run playtester init
uv run playtester doctor
```

`init` finds the class and writes `playtester.toml` with `python = "my_game:MyGame"`. In Python it is one line:

```python
import playtester
from my_game import MyGame

with playtester.open_game(MyGame) as game:
    print(game.act("sell", {"fruit": "APPLE"}).text)
```

## How your class is understood

| What | Comes from |
|---|---|
| Actions | Public methods. Type hints and defaults say what they take: numbers, texts, `Literal`, `Enum`, lists. The docstring says what they do |
| Left out | Methods that start with `_`, `get_`, `is_`, `has_` or `can_`, and those that need something a player cannot give |
| What the player sees | `observe()`, `render()`, `view()` or `as_text()`, returned or printed. Else `str(game)`. A NumPy or Pillow picture is a picture |
| What happened | Whatever an action prints or returns |
| "That is not possible" | An action raises `ValueError`, or an exception that your module defines |
| The end | `status` (such as `"won"`), or `won`, `lost`, `winner`, `game_over`, `done`: an attribute, a property or a method |
| A new game | `reset()` or `new_game()`, else the class is called again. `seed` is passed on if it is an argument, and Python's `random` gets it |
| Goal | The docstring of the class |
| Several players | `players`, and methods that take `player`. `turn` or `current_player` says whose turn it is. With `act_together(moves)` they act at the same moment |
| The same game again | `replay = True` in the class promises that the same seed and actions always give the same game. `playtester run --replay` then checks it: see below |
| For your report only | Simple attributes of the object. An agent never sees them |

A **module** with functions works in the same way (`python = "my_game"`), and so does a **Gymnasium environment**:
`playtester.open_game(gymnasium.make("FrozenLake-v1", render_mode="ansi"))`.

## The rule `replay`

With `playtester run --replay`, `replay = true` under `[agent]`, or `Playtest(..., replay=True)`, all actions are played again in a fresh
game when the play is over, without a model. The report then says one of these:

- `confirmed`: text, events, status, state and time were the same at every step. A crash that came again at the same step counts too.
- `differs at action 7: state`: the first step that led to something else, and what was different. The command then ends with exit code 1.
- `not checked: ...`: why it could not be tried, such as a game that did not start again.

Pictures are not compared. A game that does not promise `replay` stops before the start, and an adapter in another language makes the
same promise with `replay` in `can`. A `GameEnvironment` of
[this repository](https://github.com/playGlutamate/cooperative_game_evals_forever) needs neither: it opens as it is, and has the promise by
itself.

If the class does not fit, a small one of your own does: see [the page for Python](../python/README.md).

Tried on Linux with this repository's examples and with Gymnasium 1.
