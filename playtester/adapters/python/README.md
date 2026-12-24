# A game in Python

`playtester init` writes `playtester_game.py` into your game: a small class between the agent and your code. Fill in its three TODOs.

- `actions`: what a player can do.
- `act(name, arguments)`: do it. For what cannot be done, `raise Refused("There is a wall.")`.
- `observe()`: what a player sees now, as a text, or as `{"text": "...", "status": "won"}`.

It may also have `reset(seed)`, `screenshot()` that returns a PNG, and `state()` for what only you may see. The top of
[`playtester_adapter.py`](playtester_adapter.py) says it all, and [`lantern.py`](../../examples/lantern.py) is a whole game made this
way.

`playtester` runs in one Python with your game, so install it where your game's packages are:

```bash
uv add --dev playtester    # or: pip install playtester
uv run playtester doctor
```

**A game with a window**, such as one made with Pygame, can be played as it is, by its picture, keys and mouse:

```bash
playtester init --screen "python main.py"
```
