# Contributing

Pick the way in that suits you:

| You want to | Start here |
|---|---|
| Play, and say what confused you | [Playtest report](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=playtest.yml), no code |
| Design a level in a text file | [Community levels](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md), no code |
| Do something small | [First contributions](docs/first-contributions.md) |
| Write a bot that plays a game | [Your first bot](docs/first-bot.md) |
| Report a problem | [Bug report](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=bug.yml) |
| Test an idea before you build it | [Propose a game or a task](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=idea.yml) |
| Add your game | The next section |

Be kind: we have a [code of conduct](CODE_OF_CONDUCT.md). Everyone who helps can be in [CONTRIBUTORS](CONTRIBUTORS.md).

## Add your game

You do not need to post your whole game. One self-contained level that you want playtested is enough.

New here? [Your first task](docs/first-task.md) starts from a generated game that already works. [Put your first game
up](docs/first-game.md) builds one from an empty folder, with every file on the page. In short:

1. Run `uv run python -m core.cli new <your github name>/<your game>`. You get a small game that already works in the
   browser, and a task on it that already passes `check`. It prints where they are.
2. Turn the game into yours. Its class extends `interfaces.GameEnvironment`: keep it deterministic and able to run
   without a display. A game made this way has a simple page of its own (`core/page.py`). For another page, change
   `play.py`, which takes `--port` and, if you can, `--moves`; `core.cli play <environment>` finds it once `controls`
   in `environment.toml` names `keyboard`, `mouse` or `terminal`. If the game must be built first, name the script as `setup` in
   `environment.toml`, and `core.cli doctor` tells people to run it.
3. Change the task to fit. For more tasks, run `new <your github name>/<your game>/<task>`. See [authoring
   tasks](docs/authoring-tasks.md).
4. Run the checks, then open a pull request. Never done that? [Here is how](docs/first-contributions.md#how-to-send-a-change).

```bash
uv sync --all-extras
uv run python -m core.cli doctor check    # is everything here that the rest needs?
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest -n auto
uv run python -m core.cli probe <your game>     # this one works without Docker
uv run python -m core.cli check <your task>    # needs Docker
```

No Docker? Open the pull request anyway and say so. The same checks run there.
If `probe` says that another game cannot be loaded, that game needs a setup step of its own. Yours is fine.

## Rules

- Only submit games, art and sound that you have the right to share. State the license of your art.
- Run rollouts on your own account. Never share logins or keys.
- Post failures as well as wins. Do not pick the best of several runs without saying so.
- Rollouts are public. `validate` looks for personal paths, emails and keys, but read them yourself too.

## Code style

Ruff and mypy enforce the parts a machine can check. The rest:

- Pass frozen dataclasses between modules, not loose dictionaries. Dictionaries are for JSON at the edges.
- Fail loudly. A harness problem raises `InfraError` and is never scored as a model failure.
- Use `match` or an enum for a closed set of cases, and raise on anything else.
