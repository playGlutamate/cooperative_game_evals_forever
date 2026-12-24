# A game made with Pygame

Your game needs no change. In its folder:

```bash
uv tool install "cooperative-game-evals-forever @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
playtester init
playtester doctor
```

`init` writes `playtester.toml` with the command that starts your game. Correct it if you start the game in another way, such as
`uv run main.py`. Success: the first line of `doctor` is `ready`.

## What the agent gets

Pictures, and `press`, `click`, `move_mouse`, `drag`, `scroll`, `type_text` and `wait`. The game stands still while the agent thinks.
One second is always one second of the game, and the same actions lead to the same game, so a crash can be found again.

## Better reports, with a few lines

Say what the game is about, what cannot be seen in the picture, and when it is won. Put this before your main loop:

```python
try:
    import playtester_pygame
except ImportError:
    pass  # nobody tests the game: this is what your players have
else:
    playtester_pygame.connect(
        about="Catch ten stars before three fall down. Left and right move the basket.",
        observe=lambda: {"text": f"Score {score}", "status": "won" if score >= 10 else "playing"},
        reset=start_again,
    )
```

There is nothing to copy or install for it: the module is there only while `playtester` plays.

| Argument | Is |
|---|---|
| `name`, `about` | Texts. What a new player reads first |
| `observe` | A function that returns a text, or `{"text": ..., "status": "playing", "events": [...]}`. `status` is `playing`, `won`, `lost` or `over` |
| `reset` | A function that starts the game again. Without it, the program is started again |
| `state` | A function that returns what only you may see, for the report |
| `actions` | Your own actions. With `"press": ["space"], "seconds": 0.3` one is a name for keys. With `"do": function` it calls your code with the arguments |
| `controls=False` | Only your own actions, without raw keys and mouse |

**Several players at one keyboard.** Give each a name and actions of their own; they can act in the same frame:

```python
playtester_pygame.connect(
    players={
        "red": {"actions": [{"name": "jump", "press": ["w"]}, {"name": "duck", "press": ["s"]}]},
        "blue": {"actions": [{"name": "jump", "press": ["up"]}, {"name": "duck", "press": ["down"]}]},
    },
)
```

Each may also have its own `observe`, with its own `status`. A complete game: [`two_boats.py`](../../examples/two_boats.py).

[`starfall.py`](../../examples/starfall.py) is a whole game made this way.

## Good to know

- Time is Pygame's clock, its timers and waits, and Python's `time`. A thread of your own that sleeps gets no real pause.
- Random numbers of Python's `random` start the same each time. For NumPy, set a seed yourself.
- A game that draws with OpenGL has no pictures here. Use the screen for it: `playtester init --screen "python main.py"`. So does
  one that uses `pygame.Window`.
- Without a screen, as on a server, the game draws into memory. That is fine for pictures.
- To remove it all, delete `playtester.toml`.

In a container, name the package, unless your own image has it:

```toml
[container]
use = "auto"
packages = ["python3-pygame"]
```

Tried on Linux: pygame-ce 2.5 with this repository's Starfall and Two Boats and with Aliens, the game that comes with Pygame; and Two
Boats with the older `pygame` 2.5 of Ubuntu, in a container. Not tried: Windows and macOS.
