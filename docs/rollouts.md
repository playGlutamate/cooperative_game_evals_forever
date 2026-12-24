# Rollouts

A rollout is one recorded attempt at a task by one model. Runs are written to `runs/` (ignored by git), and
`run --post` copies them next to the task:

```
derived_tasks/<task>/rollouts/<model>/<run_id>/
  rollout.json                 task version and hash, model, harness, verdict, token use, final messages
  transcript.jsonl             every message and tool call (transcript_player_1.jsonl and so on for teams)
  replay.json                  only if a game was played: the state after every action
  submission.tar               what the agent handed in, exactly as it was graded, up to 10 MB
  submission_too_large.txt     instead of it, if that was larger
```

## Read an attempt

```bash
uv run python -m core.cli read                      # your newest attempt, step by step, and why it ended
uv run python -m core.cli read play_visual          # your newest at this task, or the newest posted one
uv run python -m core.cli read <rollout folder> --all
```

Long texts are cut. `--all` shows them whole.

## Watch a replay

```bash
uv run python -m core.cli replay                          # four agents solving a level together
uv run python -m core.cli replay play_visual              # the best attempt posted for a task
uv run python -m core.cli replay <rollout folder or replay.json>
```

This opens a page on your own machine that plays the game back, with every move and what the players said to each
other. Below it are the agent's own closing words, such as its note on what was fun and what was confusing, and how the
attempt was graded. Space plays; the left and right arrow keys step.

For a game played with a mouse, a ring shows where the agent clicked: gold if that did something, broken and white if not.
`replay.json` has only the clicks that the game reacted to. The page takes the others, and what the agent wrote before each
click, from the transcript.

| Option | Result |
|---|---|
| `--model haiku` | With a task name: only attempts by models with this in their name |
| `--html game.html` | One file with the game's sprites inside. It opens without a server, so you can send it to anyone |
| `--gif game.gif` | An animated GIF, 384 pixels wide |
| `--no-open` | Serves the page without opening a browser |
| `--port 8000` | Uses a fixed port |

To share one moment as a picture, with the task, the model and the result beside it:

```bash
uv run python -m core.cli card <rollout folder> card.png --step 12
```

![A card: the board after move 12, "Four carrots, eighteen moves", passed, 4 agents](media/card.png)

It is 1200 by 630 pixels, the size of a link preview. Without `--step` it shows the middle of the game. It credits
the art with the `author` and `art_license` in the game's `environment.toml`. The art keeps that license.

To put all of it on the web, or to send it to somebody:

```bash
uv run python -m core.cli site my_site --url https://you.github.io/my_site
```

This writes the gallery, every replay and every card into a new folder as plain files, about 40 MB. `--url` is optional:
with it, a link to an attempt shows its card as the preview. Nothing is published by the command itself.

Five games can be played on that site with nothing installed. Their own Python servers run inside the browser tab, with
[Pyodide](https://pyodide.org), which the command downloads (`--no-games` leaves it out). Browsers allow that only for a page
that a web server sends, so the command also prints how to try it on your machine. To add your game, see `GAMES` in
`core/browser.py`: it must need nothing but Python's standard library to play.

Replays store states, so the viewer holds no game rules. It draws them with the environment's
`web/render.js`, a module without imports that exports two functions:

```js
export async function loadSprites(baseUrl) {}                      // baseUrl is the assets/ folder
export function drawState(ctx, state, sprites, { tile, frame }) {} // draws one state at the canvas origin
```

The state needs a `grid` with one string per row, which sets the canvas size. Without that module, the HTML page
uses pictures from the environment's `render_png()`. GIFs always do.

### Games with a player of their own

A game that is better watched in another way can bring its own page. `replay <game>` then opens its first film, and
`replay <film file>` any other one. With `from_replay`, the recorded runs of its tasks open there too. It says so in a `[film]` table in `environment.toml`: see `core/films.py`.

A task can also bring a page for its own attempts, in `watch/page.py` next to its `task/` folder. `replay` then uses that one, and
it needs no `replay.json`. `two_walkers` is the example.

## Grade a posted attempt again

You need not believe a record. With Docker, this runs the task's own grader on what the agent handed in, and says where the
record claims something else:

```bash
uv run python -m core.cli regrade --compare <rollout folder>
```

It covers what `validate` cannot see, such as a game that did not start at the beginning. It does not prove that a model made
the attempt. The first 26 attempts have no `submission.tar`: they were posted before it was kept.

A difference does not always mean that the record is wrong. Some graders run a program that the agent wrote, such as a bot,
and that can do a little better or worse with the speed of the machine and with chance. Grade it a few times.

A pull request that posts or edits attempts gets this check too. A difference fails it, unless the grader may run the agent's
program (tasks of kind `workspace`): then a warning asks a person to look. Such a pull request should change nothing in
`core/`, because the check runs the code that the pull request brings.

## Check rollouts before posting

```bash
uv run python -m core.cli validate
```

It prints only what is wrong, then how many it checked and how many replays it played again. `--all` shows every
check. Every posted rollout must:

- have a readable `rollout.json` that agrees with its folder names and its task;
- come with `submission.tar`. A task where agents make files also accepts the note that it was too large. The first 26
  attempts have neither, so `core/first_attempts.txt` holds a hash of each, and they may not change;
- be real files, not links;
- match the current hash of `task/`. After a task changes, its old rollouts fail and must be replaced;
- have met the same game: see the next section;
- have a replay that gives the same states when its actions are played again;
- claim no more than that replay shows. An attempt that passed has the outcome `won`. In a match `won` means that
  player 1 won and `lost` that player 1 did not, while a match that a player gave up may still be `playing`;
- hold no home folder paths, email addresses, API keys or tokens. The report names the file and line, not the text.
  This is a pattern search, so read a transcript yourself before you post it. It also looks into `submission.tar`, but not
  into compressed files in it. If it finds something real there, do not post that attempt: a submission that was edited is
  no longer the one that was graded.

Then `uv run python -m core.cli results` adds the attempt to the tables in [docs/results.md](results.md). A test fails while
they are out of date, and says so.

### When you change a game that has rollouts

The hash of `task/` does not cover the files that a task copies from the game's `environment/`. `<game>/seal.json` does: posting a
rollout notes which files the task copied, for this version of the game. Files that it copies from another game or another
task count too, for the game that the task belongs to. If one of them changes later, `validate` and the tests
fail and say so. Then either undo the change, or raise `version` in `environment.toml` and run:

```bash
uv run python -m core.cli seal <game>
```

Rollouts made with the old version stop counting for the tasks whose copied files have changed, and `validate` fails until you remove
those. Git keeps them. A game without posted rollouts needs no seal. The files that tasks copy from `interfaces/` and `core/` are not covered.
Write plain paths in a task's `COPY` lines: a test refuses variables, brackets, here-documents and bind mounts, because a file that
is copied in such a way could change unseen.

### Rules for replays

Playback starts from the replay's own `initial_state`, so other levels work. These rules apply to verifiers that
write replays:

- A state may leave fields out, such as undo history, but every state must leave out the same ones.
- An action the environment does not have, such as a passed turn, must leave the state exactly as it was.
- An unfinished game may have the outcome `lost`, for a task that sets its own move limit.
- `restart` returns to the environment's own level. A replay that starts elsewhere and restarts cannot be checked.
- Set `"resimulate": false` in the replay's `meta` when the game was modified or the replay cannot be checked.
  With `--all`, the report then says `SKIPPED`.

## Find rollouts

```bash
uv run python -m core.cli catalog                                      # passes/attempts, as a Markdown table
uv run python -m core.cli catalog --capability multi_agent_coordination
uv run python -m core.cli catalog --model haiku --task basic_play_test --json
```

`--json` prints environments, tasks and full rollout records with their paths. Rollouts of an older version of a
task, or made with other files of its game, have `"current": false` and do not count in the table.

The same from Python:

```python
from core.rollouts import load_catalog

for rollout in load_catalog().select(capability="interactive_rule_discovery", model="opus").rollouts:
    print(rollout.record.run_id, rollout.record.verdict.passed)
    messages = rollout.transcripts()[0]
    replay = rollout.replay()
```
