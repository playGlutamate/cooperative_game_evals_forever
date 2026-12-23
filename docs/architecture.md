# Architecture

| Path | Holds | Changes |
|---|---|---|
| `interfaces/` | Data types and base classes that everything shares | Rarely, with a schema version bump |
| `core/` | Runner, containers, replay, validation, probes | Rarely |
| `taxonomy/taxonomy.toml` | The capabilities a task may claim to measure | By pull request |
| `playtest_environments/<shard>/<user>/<environment>/` | A game and the tasks built on it | By its owner |
| `benchmarks/*.toml` | Named, versioned lists of tasks from any environment | By pull request |

`<shard>` is the first two letters of the GitHub username in lowercase, so no folder grows with the whole
community and contributors do not edit the same files.

A **harness** is what runs the model: `core/agent.py` or `core/openai_agent.py`. `core/harness.py` says what a new one
must do. Agents
from outside join through `core/outside.py`. They are not isolated, so their harness starts with `outside-` and their
results have a table of their own. Every record names its harness, and results from different ones are never added up. See [models](models.md).

## Environments, tasks, benchmarks

An **environment** is a playable game. A **task** is one challenge derived from it, with its own prompt, containers
and grader. A **benchmark** is a list of tasks. One environment can feed many tasks, and one task can appear in
many benchmarks.

## Isolation

![The model calls tools, the game answers from a container without a network, and a separate grader replays the moves](media/first-game/attempt.svg)

*A session task. In a workspace task, a container with a shell takes the place of the game.*

1. The model runs on the host with only the task's tools. In the Claude harness, built-in tools, settings and plugins
   are off. In the OpenAI-compatible one there are none: it sends the task's tools and refuses any other name.
2. The game or workspace runs in a container with no network.
3. The grader runs in a third container after the attempt, and replays the actions itself.

Model logins and keys never enter a container. `python -m core.cli probe` checks that these limits still hold.
It also plays every environment twice and compares the results. An environment with more than one mode lists the
others in `[[probe]]` tables in its `environment.toml`.

## Life of a task and its rollouts

1. **Draft:** the reference solution passes and an empty attempt fails (`check`).
2. **Released:** merged with a version. Every rollout stores a hash of the task folder.
3. **Changed:** any edit to `task/` changes the hash, so `validate` rejects the old rollouts. Bump the version,
   remove them (git keeps the history) and run new ones.
   If only the grader changed, the saved work can be graded again instead: `regrade runs/<run_id>`. The record then
   says which version graded it first, in `regraded_from`.
4. **Retired:** drop it from `benchmarks/`. The folder stays so old results can be reproduced.

Tasks here are public, so future models may have seen them in training. Compare models released close together, and
keep private levels of your game for held-out tests.

## Games in their own repository

Keep a game in its own GitHub repository and link it as a git submodule, pinned to a commit:

```bash
git submodule add https://github.com/<user>/<repo> playtest_environments/<shard>/<user>/<environment>
```

The linked repository uses the same `environment/` and `derived_tasks/` layout and is found automatically.

## Games that cannot be shared

An environment can hold only an adapter, and ask people to supply files they own. Never commit ROMs, commercial
assets or footage of games you do not have the rights to.
