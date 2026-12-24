# Instructions for agents

You are in a repository of games, tasks built on them, and recorded attempts ("rollouts"). Run every command from the
repository root, the folder that holds this file. Do the steps in order and compare what you see with what is written.

Two commands say little for a long time, and that is normal: `check` for some minutes the first time, and `run` for as long as
the attempt lasts, with a line about how far it is every ten minutes at most. Give them a long time limit, or run them in the background. Do not stop them because nothing is printed.

If you see `No module named 'core'`, you are in the wrong folder: go to the one that holds this file.

On Windows, every command here works in PowerShell if you type it as one line. The repository needs a short folder, such as
`C:\src`, and `git clone -c core.longpaths=true`. To set a variable, write `$env:OPENAI_API_KEY = "..."`. Our
automatic checks run the first steps on Windows and macOS too, but nobody has followed this page there by hand yet.

## 1. Set up

```bash
uv sync
uv run python -m core.cli doctor
```

Success: the first line of `doctor` is `Play and watch games: ready`. If a line starts with `MISSING`, the line below it
says how to fix it. A line that starts with `skipped` is optional. If `uv` is not found, install it from
https://docs.astral.sh/uv/ first.

## 2. Pick what the person wants

| They want to | Do |
|---|---|
| See something | Step 3 |
| Play a game | Step 4 |
| Choose a task, or know whether one works | Step 5 |
| Have a model attempt a task | Step 6 |
| Have Codex, Gemini CLI or another agent attempt a task | [docs/your-agent.md](docs/your-agent.md). It uses the person's plan: ask them first |
| Beat a record, such as the best heart drawn with gravity | [docs/records.md](docs/records.md). No Docker, key or account |
| Write a bot for a game | [docs/first-bot.md](docs/first-bot.md), seven small steps. No Docker, key or account |
| Change or add something | Step 7 |

## 3. Watch a recorded game (no Docker, key or account)

```bash
uv run python -m core.cli replay --gif four_carrots.local.gif
```

Success: the last line is `wrote four_carrots.local.gif`. Show that file to the person. Without `--gif`, the command opens
a page in the browser and **keeps running until it is stopped**, so start it in the background.

`uv run python -m core.cli gallery` opens one page with every game, to watch and play them. It also **keeps running until it
is stopped**.

To watch another one, give a task name, and part of a model name if you like:
`uv run python -m core.cli replay play_visual --model haiku --gif visual.local.gif`

To train something and watch it learn: `uv run python -m core.cli train teach_a_worm` teaches a worm to crawl in a minute or two on
four cores. It opens a page and also **keeps running until it is stopped**. With `--no-page` it only prints, and ends by itself.
Success: a line with `The best worm on 1,000 new lives`.

`uv run python -m core.cli train deeproot` does the same with a bot for a whole game. It takes 14 to 19 minutes on four
cores, or about four with `--only fight`. Success: a line that starts with a time and `Test: won`. How many it wins depends on `--seed`: so
far between 144 and 187 of 200, and a lower number is a valid result too.

## 4. Play a game (no Docker, key or account)

From the terminal. `U D L R` move, `Z` undoes, `X` restarts:

```bash
uv run python -m core.cli play --moves URR
```

Success: one line of JSON that contains `"status": "playing", "moves": 3`. Every call starts a new game, so send all your
moves each time.

For a person, `uv run python -m core.cli play` opens the game in the browser, and a name opens another one, such as
`play wickerwood`. They all **keep running until they are stopped**.

## 5. Test a task (needs Docker)

```bash
uv run python -m core.cli list starter
uv run python -m core.cli check predict_the_board
```

Success: `list starter` prints five tasks, each marked `[good first task]`, and `check` prints two lines that start with
`ok`. `list` alone prints every task, grouped by game: how long it may take, whether the model must see images, how many
players it has, and which models have tried it. The name above a task's title is what `check` and `run` take.

## 6. Have a model attempt a task (needs Docker and a model)

**This uses the person's plan, credits or server. Ask them first.** With a Claude login:

```bash
uv sync --all-extras    # once, only for Claude and for `join`: about 160 MB
uv run python -m core.cli doctor run
uv run python -m core.cli run safe_till_dawn --model claude-haiku-5-5
```

`safe_till_dawn` has the shortest limits, 15 minutes and 40 turns, and `predict_the_board` is short too. `run starter` runs a
list of such tasks, `list ladder` prints the way up from there (with `--open`, a page with the person's own attempts, which
keeps running until it is stopped), and [docs/models.md](docs/models.md) says how much each one shows the model.

Success: a line that starts with `PASS` or `fail`, then the folder with the record. Both are valid results. `INFRA` means
that the attempt could not be made: read the message, fix that and run it again. The lines below the result say why the model
stopped, and `uv run python -m core.cli read` prints every step of the newest attempt. If the command is stopped, by Ctrl+C or by a
time limit of yours, the model stops too, and nothing is recorded.

With OpenAI, or any server that speaks its API, plain `uv sync` is enough. Set `OPENAI_API_KEY`, `OPENAI_BASE_URL` or both, and write
`--model openai:<name>`. [docs/models.md](docs/models.md) has the values for common servers. Never ask the person to paste
a key into the chat, and never write one into a file.

## 7. Change something

To add a game, [docs/first-task.md](docs/first-task.md) leads you through it in nine small steps. It starts with the commands
below. `newcomer` is the person's GitHub name and `pebbles` the game's name:

```bash
uv run python -m core.cli new newcomer/pebbles
uv run python -m core.cli play pebbles --moves RD
uv run python -m core.cli check win_pebbles
```

Success: `new` prints two lines that start with `Created`, `play` prints JSON with `"found": 1`, and `check`, which needs
Docker, prints two lines that start with `ok`. Then change the game in small steps, and repeat these commands after each.

Read [CONTRIBUTING.md](CONTRIBUTING.md), and [docs/authoring-tasks.md](docs/authoring-tasks.md) if it is a task. Then:

```bash
uv run ruff check .
uv run ruff format --check .
uv sync --all-extras    # mypy also reads the code that runs models
uv run mypy
uv run pytest -n auto
```

Success: `All checks passed!`, `... files already formatted`, `Success: no issues found`, and a last line with `passed`
and without `failed`. Tests of a game that `doctor` lists as `skipped` count as `skipped` here too.
The tests take one to six minutes. To be quicker while you work, name a folder: `uv run pytest <folder>`.

## Never do this

- Never edit a file in a `task/` folder that already has rollouts. One changed byte makes them invalid.
- Never write, edit or invent a rollout, score or result. Only `core.cli run` makes them.
- Never skip, weaken or delete a test to make it pass.
- Never commit keys, email addresses or paths from the person's machine.
