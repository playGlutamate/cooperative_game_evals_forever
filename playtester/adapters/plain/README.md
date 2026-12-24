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
| For your report only | Simple attributes of the object. An agent never sees them |

A **module** with functions works in the same way (`python = "my_game"`), and so does a **Gymnasium environment**:
`playtester.open_game(gymnasium.make("FrozenLake-v1", render_mode="ansi"))`.

If the class does not fit, a small one of your own does: see [the page for Python](../python/README.md).

Tried on Linux with this repository's examples and with Gymnasium 1.
