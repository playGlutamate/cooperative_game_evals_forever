# A game in Python with a window: turtle, tkinter, Arcade and others

Your game needs no change. In its folder:

```bash
uv tool install "cooperative-game-evals-forever @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
playtester init
playtester doctor
```

`init` writes `playtester.toml` with the command that starts your game. Success: the first line of `doctor` is `ready`. The agent sees
the window, and has a keyboard and a mouse. The game stands still while it thinks.

- On Linux without a screen, install Xvfb: `sudo apt install xvfb`. On Windows and macOS this way works only in a container:
  `playtester run --container`.
- `size` under `[screen]` is the size of the whole screen, `1280x720` if you leave it out. Your game's own size makes pictures clearer.
- A picture is all that the agent gets. If a game has its rules in a class of its own, that class can be played as well, with words:
  see [the page for classes](../plain/README.md).
- Pygame has [a page of its own](../pygame/README.md), which does more.

[The page about the screen](../../screen/README.md) says how it works. Tried on Linux with a small game made with turtle, Python 3.12.
Not tried: the other libraries in the list, which `init` only recognises.
