# Architecture

![Who plays, one attempt, what is kept, and the folder of one game. The game and the grader run in separate containers, built from the environment and task folders, and the attempt is kept beside the task](media/architecture.svg)

An **environment** is a playable game. A **task** is one challenge made from it, with its own prompt, containers and grader.
A **rollout** is one recorded attempt at a task. A **benchmark** is a named list of tasks from any game.

## What lives where

| Path | Holds | Changes |
|---|---|---|
| `playtest_environments/<shard>/<user>/<game>/` | A game, its tasks and their rollouts | By its owner |
| `playtester/` | The engine: how a game is played, by whom and where. It also works alone, in anybody's own repository | Often |
| `core/` | What evals add, behind `core.cli`: tasks, hidden graders, records, the gallery | Rarely |
| `interfaces/` | Data types and base classes that games, tasks and records share. Tasks copy files from here | Rarely, with a schema version bump |
| `taxonomy/taxonomy.toml` | The capabilities a task may claim to measure | By pull request |
| `benchmarks/*.toml` | Lists of tasks | By pull request |

`<shard>` is the first two letters of the GitHub name in lowercase, so no folder grows with the whole community.

## One engine, two uses

A **playtest** asks what a game is like to play. An **eval** asks whether a model can solve a task. Both use the same engine,
`playtester/`:

- **One interface for games**, `playtester.Game`. A game in the gallery is a `GameEnvironment`, and the engine opens it as it is.
- **The containers**, in `playtester/containers/`, and **the loops that talk to a model**, in `playtester/agents/`.
- **Replay**, which is optional. A game may promise that the same seed and actions always give the same game. With the rule
  `--replay`, a playtest checks that.

`core/` imports `playtester/`, never the reverse, and a test holds that.

One rule differs:

| | Where the game runs | Who judges |
|---|---|---|
| An eval | Always in Docker, with the same limits for everyone | A grader in a fresh container. If a game was played, it replays the moves |
| A playtest | Where the game is. In a container only if you ask, with `--container` | Nobody grades it: you get a report |

The package that people install holds only `playtester/`. Tasks, graders, records and `core.cli` need a checkout of this
repository.

## Inside a game's folder

| Path | Holds |
|---|---|
| `environment/` | The rules and levels. Tasks copy files from here |
| `derived_tasks/<task>/task/` | The prompt, the settings, the containers, the grader and a reference solution |
| `derived_tasks/<task>/rollouts/` | Every posted attempt |
| `seal.json` | Which game files the attempted tasks copied. Made by a command, only once there are rollouts |
| `page/` | Optional: how people play it in the browser. Kept out of `environment/`, it can change without touching any task |

Other folders, such as `baselines/`, hold the author's own tools. No task copies them.

## Who plays

A **harness** is what runs the model. New rollouts name their harness; the first 26 do not, and count as
`claude-agent-sdk`. Results from different harnesses are never added up.

| Harness | Runs | Isolated |
|---|---|---|
| `claude-agent-sdk` | Claude models, in `playtester/agents/claude.py` | Yes: only the task's tools. Built-in tools, settings and plugins are off |
| `openai-chat` | Any OpenAI-compatible server, in `playtester/agents/openai.py` | Yes: it sends only the task's tools and refuses any other name |
| `outside-<agent>` | Your own agent over MCP, in `core/outside.py` | **No.** It has its own shell and internet, so its results have a table of their own |

`core/harness.py` says what a new one must do, and [Choosing a model](models.md) how to use them.

## One attempt

1. The model runs on the host and can only call the task's tools. An outside agent has these beside its own.
2. The game, or a workspace with a shell, runs in a container with no network.
3. Afterwards a grader in a fresh container gets the list of moves or the files, never the model's word for it. If a game was
   played, it plays the moves again from the start.
4. If the harness itself fails, there is no result: that is an `INFRA` error, not a loss. A workspace that stops is graded,
   because the agent can stop it.
5. The rollout keeps the messages, the verdict, the replay if a game was played, and what was handed in (`submission.tar`, or a
   note that it was too large). So anyone can grade it again: `regrade --compare <rollout folder>`. The first 26 attempts came
   before that; `core/first_attempts.txt` holds a hash of each, so that they cannot change.

Logins and keys never enter a container. `core.cli probe` checks that these limits hold, and plays every game twice to see
that the same moves give the same game.

## Life of a task and its rollouts

1. **Draft:** `check` shows that the reference solution passes and that an empty attempt fails.
2. **Released:** merged with a version. From its first rollout on, `task/` and the game files that it copies are watched, and
   `validate` fails if one changes.
3. **Changed:** raise the version, remove the rollouts that no longer match and run new ones:
   [Rollouts](rollouts.md#when-you-change-a-game-that-has-rollouts) has the steps. If only the grader changed,
   `regrade runs/<run_id>` grades the saved work again, and the record says so.
4. **Retired:** drop it from `benchmarks/`. The folder stays, so old results can be reproduced.

Nothing watches the files that a task copies from `interfaces/` and `core/`, so be careful there.

Tasks here are public, so future models may have seen them in training. Compare models released close together, and
keep private levels of your game for held-out tests.

## Games in their own repository

Keep a game in its own GitHub repository and link it as a git submodule, pinned to a commit:

```bash
git submodule add https://github.com/<user>/<repo> playtest_environments/<shard>/<user>/<environment>
```

The linked repository uses the same `environment/` and `derived_tasks/` layout and is found automatically. Link it by its
`https://` address, and keep it public: our CI fetches it, and checks its tests, tasks and attempts whenever the link moves.
If the repository disappears later, CI warns and leaves the game out. So let our pages link to that repository, never to a
file in the folder, which may be empty.

## Games that cannot be shared

An environment can hold only an adapter, and ask people to supply files they own. Never commit ROMs, commercial
assets or footage of games you do not have the rights to.
