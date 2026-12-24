# A text game in Python

A game that uses `print()` and `input()` needs no change. In its folder:

```bash
uv tool install "cooperative-game-evals-forever @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
playtester init
playtester doctor
```

`init` writes `playtester.toml` with the command that starts your game. Success: the first line of `doctor` is `ready`.

The agent sees what your game prints, and has one action: `enter`, which types a line. The docstring at the top of your file is what it
reads first, so say the goal there. When the program ends, the game is over. If it ends with an error, that is a finding in the report.

- Pauses made with `time.sleep()` are skipped, and colours are left out.
- Python's `random` starts the same each time, so that a playtest can be repeated.
- Games that read single keys (`curses`, `msvcrt`) or that run on `asyncio` are not supported.
- To remove it all, delete `playtester.toml`.

Tried on Linux. Not tried: Windows and macOS.
