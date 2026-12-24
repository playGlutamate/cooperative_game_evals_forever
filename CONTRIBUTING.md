# Contributing

Pick the way in that suits you:

| You want to | Start here |
|---|---|
| Play, and say what confused you | [Playtest report](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=playtest.yml), no code |
| Design a level in a text file | [Perihelion](playtest_environments/pl/playglutamate/perihelion/community_levels/README.md): throw a comet through rings. [Carrot Count Sheep](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md): push sheep in order. No code |
| Beat a record | [Three boards](docs/records.md), by hand, with a program or with your coding agent |
| Do something small | [First contributions](docs/first-contributions.md) |
| Write a bot that plays a game | [Your first bot](docs/first-bot.md) |
| Report a problem | [Bug report](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=bug.yml) |
| Test an idea before you build it | [Propose a game or a task](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=idea.yml) |
| Add your game | The next section |

Be kind: we have a [code of conduct](CODE_OF_CONDUCT.md). Everyone who helps can be in [CONTRIBUTORS](CONTRIBUTORS.md).

## Add your game

You do not need to post your whole game. One self-contained level that you want playtested is enough.

[Your first task](docs/first-task.md) leads you from a generated game that already works to a task for an agent. Have a small
Python game already? [Bring it](docs/bring-your-game.md). [Authoring tasks](docs/authoring-tasks.md) is the reference.

Then run the checks and open a pull request. Never done that? [Here is how](docs/first-contributions.md#how-to-send-a-change).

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

## Change the engine

Playtests and evals share one engine, `playtester/`. [Architecture](docs/architecture.md#one-engine-two-uses) says what is where.

| You want to change | Go to |
|---|---|
| How containers start, or how files go in and come out | `playtester/containers/` |
| How a model is asked and answered | `playtester/agents/`: `loop.py`, `claude.py` and `openai.py` |
| The limits and images of a task's containers | `core/containers.py` |
| What an eval asks of a model loop, such as its turns and its record | `core/harness.py` |

Never import `core`, `interfaces` or a game in `playtester/`: people install it without them.

A change for playtests must not change what a task gets, or old and new results can no longer be compared. These tests pin it.
If one fails, change the code, not the test:

| Test | Pins |
|---|---|
| `tests/test_what_an_eval_sends.py` | Every word that a model is sent, and how it is started |
| `tests/test_what_docker_is_told.py` | The commands that Docker gets: limits, shell and grader |
| `tests/test_what_a_task_collects.py` | Which files come out of a workspace. Needs Docker |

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
