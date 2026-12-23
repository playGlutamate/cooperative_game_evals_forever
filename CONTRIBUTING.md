# Contributing

You do not need to post your whole game. One self-contained level that you want playtested is enough.

New to this? [Your first task](docs/first-task.md) goes through all of it with an example.

1. Run `uv run python -m core.cli new <your github name>/<your game>`. You get a small game that already works in the
   browser, and a task on it that already passes `check`. It prints where they are.
2. Turn the game into yours. Its class extends `interfaces.GameEnvironment`: keep it deterministic and able to run
   without a display. A game made this way has a simple page of its own (`core/page.py`). For another page, change
   `play.py`, which takes `--port` and, if you can, `--moves`; `core.cli play <environment>` finds it once `controls`
   in `environment.toml` names `keyboard`, `mouse` or `terminal`. If the game must be built first, name the script as `setup` in
   `environment.toml`, and `core.cli doctor` tells people to run it.
3. Change the task to fit. For more tasks, run `new <your github name>/<your game>/<task>`. See [authoring
   tasks](docs/authoring-tasks.md).
4. Run the checks, then open a pull request.

```bash
uv sync --all-extras
uv run python -m core.cli doctor check    # is everything here that the rest needs?
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -n auto
uv run python -m core.cli probe <your game>
uv run python -m core.cli check <your task>
```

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
