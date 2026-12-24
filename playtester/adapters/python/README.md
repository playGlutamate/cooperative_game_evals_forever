# A game in Python

Most games in Python need no adapter. `playtester init` finds out which page is yours:

- [a class](../plain/README.md) with methods, a module or a Gymnasium environment,
- [a text game](../console/README.md) with `print()` and `input()`,
- [Pygame](../pygame/README.md).

This page is for everything else.

`playtester init` writes `playtester_game.py` into your game: a small class between the agent and your code. Fill in its three TODOs.

- `actions`: what a player can do.
- `act(name, arguments)`: do it. For what cannot be done, `raise Refused("There is a wall.")`.
- `observe()`: what a player sees now, as a text, or as `{"text": "...", "status": "won"}`.

It may also have `reset(seed)`, `screenshot()` that returns a PNG, and `state()` for what only you may see. The top of
[`playtester_adapter.py`](playtester_adapter.py) says it all, and [`lantern.py`](../../examples/lantern.py) is a whole game made this
way.

`playtester` runs in one Python with your game, so install it where your game's packages are:

```bash
uv add --dev "cooperative-game-evals-forever @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
uv run playtester doctor
```

**A program in Python that has a loop of its own** can speak to `playtester` from inside. Copy
[`playtester_adapter.py`](playtester_adapter.py), make the same kind of object, and call `serve(game)` where the game would begin.
Then `playtester.toml` holds the program's `command`.
