# Authoring a task

New here? Start with [Your first task](first-task.md). This page is the reference.

`uv run python -m core.cli new <user>/<environment>/<task>` creates one to start from, and the game too if there is none
yet. With a new game it passes `check` at once; on a game that exists, you write the solution and the partial credit.

## Pick a shape

![Four shapes: one agent plays a game, a team shares one board, two agents play against each other, or an agent with a shell hands in a file](media/task_shapes.svg)

| Shape | `task.toml` | One to read first |
|---|---|---|
| Solo | `kind = "session"` | [`basic_play_test`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test) |
| Team | `kind = "session"`, `players` above 1 | [`multi_agent_4p`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p) |
| Opponents | the same, with `competitive = true` | [`head_to_head`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/head_to_head) |
| Workshop | `kind = "workspace"` | [`add_hole_mechanic`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic) |

## The files

![Three boxes: the model calls tools, the game answers from a container without a network, and a separate grader replays the moves](media/attempt.svg)

You write three things: a **game**, a **session** that lets an agent play it, and a **grader** that plays the recorded moves
again. In a workshop, a container with a shell takes the place of the session. The agent never touches the game itself, and
saying "I won" is worth nothing.

A task lives at `playtest_environments/<shard>/<user>/<environment>/derived_tasks/<task>/`:

```
task/
  task.toml            settings, checked by core/tasks.py
  instruction.md       the prompt. {{player}} becomes 1, 2, 3...
  session/Dockerfile   session tasks: the live game container
  workspace/Dockerfile workspace tasks: the container the agent has a shell in
  verifier/Dockerfile  grades the submission; the agent never sees it
  solution/            reference solution
rollouts/<model>/<run_id>/   recorded attempts
README.md
```

Docker builds use the **repository root** as context. Copy `interfaces/`, any `core/` file you need and the
environment by full path. Containers run with no network, 768 MB of memory, one CPU and 256 processes.
Session containers also have a read-only filesystem.

The game itself is a class in `environment/` that extends `interfaces.GameEnvironment`. It must run without a display, and the same
seed and moves must always give the same game. `controls` in `environment.toml` tells `core.cli play` how people play it:
`keyboard`, `mouse` or `terminal`. For a page of your own, change `play.py`, which takes `--port` and, if you can, `--moves`. If the
game must be built first, name the script as `setup`, and `core.cli doctor` tells people to run it.

## task.toml

```toml
schema = "cge-task/1"
id = "<user>/<environment>/<task>"     # must match the folders
version = "1.0.0"
title = "..."
kind = "session"                       # or "workspace"
capabilities = ["interactive_rule_discovery"]   # from taxonomy/taxonomy.toml

[agent]
players = 1
competitive = false                    # true: the players are opponents and one of them wins
max_turns = 100
timeout_sec = 1800

[workspace]                            # workspace tasks only
workdir = "/workspace"
artifacts = ["/workspace/solution.json"]
image_tool = true                      # adds view_image(path)

[verifier]
timeout_sec = 120
```

## Session tasks

Subclass `core.session.GameSession` and call `serve(session)`. Agents only get the tools it describes: no shell,
no files. In shared games, return `wait=True` when it is not that player's turn. The runner holds the call and
retries it after another player acts. `follow_up="tool"` makes the runner call that tool next for the same
player and join both results. Implement `leave(player)` so a player who stops does not block the rest.
Only add data to stdout through `serve`; log to stderr.

`export()` becomes `/submission/session.json`. The verifier replays its actions from the start with its own copy
of the engine instead of trusting a claimed result. `solution/actions.json` is a list of
`{"player": 0, "tool": "...", "arguments": {}}`.

### Players against each other

Set `competitive = true`. The verdict's `passed` then only means that a complete, legal match was played, and
`Verdict.winner` names the winning player, counted from 0 (none for a draw). `catalog` lists these tasks as wins,
losses and draws in a table of their own and leaves them out of the solved totals.

Give `--model` and `--effort` once per player, player 1 first:

```bash
uv run python -m core.cli run head_to_head --model claude-opus-5-6 --model claude-haiku-5-5
```

Run every pairing both ways round, since the two sides are rarely equal. Never show a player anything that depends
on a choice the other has made in secret, including a changed wait or error message.

## Workspace tasks

The agent gets `bash`, plus `view_image` if enabled. Files in `artifacts` are copied to `/submission/<file name>`
and may be missing. Symbolic links are left out, so they cannot lead to your reference. So is anything over 256 MB, or
with folders more than 64 deep. `solution/solve.sh` runs inside the workspace from `/solution`.

A workspace container that has stopped counts as the agent's doing, because the agent can stop it: its files are
missing and the attempt is graded.

## Verifiers

Read `/submission` (read-only) and write `/verdict/verdict.json` with `interfaces.Verdict`. Every bad or missing
submission must produce a failing verdict, never a crash. Run submitted code in a subprocess, never in the
verifier's own process. If a game was played, also write `/verdict/replay.json` with `interfaces.Replay`.
If no game was played, write what a page about the attempt would need, such as the answer as you read it, to
`/verdict/shown/`. It is kept with the attempt, so keep it small.
If the shipped environment cannot draw those states, also write one PNG per state to `/verdict/frames/`
(`0000.png` is the start), and the viewer shows those instead. Optional `0003_000.png`, `0003_001.png` and so on
play on the way to state 3.

## Tasks that take a program apart

If an answer has to be exact, write down in the prompt every convention that is graded: format, size, colour
conversion, where time starts. Keep the reference in `verifier/` only, confirm it in two independent ways, and pin
the hash of the original file so that nobody is graded against another version.

"No emulator" can only mean that none is provided. Agents may write their own, and Docker Desktop runs programs for
other processors in every container through `qemu`, even when the image does not contain it.

## Tasks about learning

Numbers with names make a poor learning task, because their meaning can be reasoned about. Bodies and nets make a good one, as in
[Teach a worm](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/teach_a_worm). Two tasks were dropped before anybody built them, both tried by an author who knew the game:

| Dropped task | By reasoning and a few looks | By training |
|---|---|---|
| The plan of a bot that plays all of Deeproot, won of 400 | 330 after 4 looks | 226 to 348 |
| The 62 numbers of a Wickerwood walker, in a wood with changed cards, won of 1,000 | 702 after 3 looks, 768 after 11 | 814 to 855 in an hour |

A fixed design with a fast simulator at hand is no better, because blind trying beats thinking. We dropped a garden of 60 blocks that had to keep
monsters away from a sleeper: a night took about 10 ms to play, and a random search of about 30 lines won 94% of new nights after two minutes, while the best
of our hand-made gardens won 51%. Give the agent a budget that it cannot get around, as in
[Strange worms](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_worms), or things that it meets only in the grader.

So try the lazy ways before you build: reason, copy what the repository has, and take the best of many random tries. Decide the limit first.

## Make it hard to fake

An agent that is stuck will try whatever works. Before you publish, try to win your own task without playing it.

| The shortcut | What closes it | Where to see it |
|---|---|---|
| Claim a win | The grader replays the actions and ignores what anyone says | [`basic_play_test`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test/task/verifier/verify_play.py) |
| Find the answer lying around | The reference is in `verifier/` only, and the workspace image gets only what the agent may see | [`extract_first_frame`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_first_frame) |
| Read a hidden rule in a message | A test searches the prompt, the tools and the replies of a winning game for words that give it away | [`basic_play_test`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test/tests/test_task.py) |
| Hand in code that attacks the grader | It runs as another user, in a folder without the reference or the verdict | [`add_hole_mechanic`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic/task/verifier/jail.py) |
| Learn what the opponent chose | Both players get the same answer, whoever chose first | [`head_to_head`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/head_to_head/task/session/duel_session.py) |
| Win by luck | Let random moves play it a few hundred times. If they often win, make the level harder or the budget smaller | |

## Before you open a pull request

```bash
uv run python -m core.cli check <task>
```

The reference solution must pass and an empty attempt must fail.

If your game is in [docs/results.md](results.md), `uv run python -m core.cli results` adds the task to its table. Never type a row
yourself. A new game does not have to be there.

If you changed something that several tasks share, `check all --changed-since main` checks every task that your change can
affect. CI does the same for a pull request, and checks all tasks once it is on main.

## Give people something to beat

A task with a number that can always get better, such as moves, frames or a distance, can keep a board of records. The
gallery and the site then show the best entry, and `core.cli record` leads people through beating it. Add:

- `record.toml` beside `task/`, which names the program that measures a file, and says what the number counts. Copy
  [this one](../playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart/record.toml). List your own
  search programs under `programs`, so that nobody takes them for people;
- `records/`, with at least one entry: `<number>_<GitHub name>.<ending>`, such as `0341_ada.txt`;
- a section called "Beat the record" in the task's README, and a test that measures every entry again.

See [records.md](records.md) for what a person then sees.

## After it is released

Then `task/` and the game files that it copies must stay as they are: [Rollouts](rollouts.md#when-you-change-a-game-that-has-rollouts)
explains why, and what to do if one has to change. To see what your tasks copy:

```bash
grep -rhE "^COPY .*playtest_environments" playtest_environments/<shard>/<user>/<environment>/derived_tasks/*/task/*/Dockerfile
```

So keep what you want to go on improving, such as the web page and its art, in a folder that no Dockerfile copies, such as
`page/`.
