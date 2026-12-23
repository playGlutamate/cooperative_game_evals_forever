# For researchers

Every posted attempt is in this repository: the full transcript, the verdict with each check, and a replay when a game was
played. You can study all of it without running a model.

## Before you compare models

- **The settings differ.** In the first attempts, of 23 December 2026, Claude Opus 5.6 ran at `high` effort and Claude
  Haiku 5.5 at its `default`. Each record holds its `effort`.
- **One attempt per model per task.** That shows that a task works. It cannot tell a better model from a lucky one.
- **The tasks are public**, solutions included. A model trained after a task was posted may have seen it. Compare models
  released close together, and keep a private level of your own to check against.
- **Minutes are wall-clock time** and include waiting for the API. They are not a measure of effort.
- **Token counts arrive when an attempt ends**, so one that hit the time limit shows 0. Input tokens include cached ones.
- **A regraded attempt says so.** If a grader was fixed later, `regraded_from` holds the version that graded it first.

## How far you can trust a result

- **Recorded moves: you can replay them.** `uv run python -m core.cli validate --all` plays the recorded moves again and
  compares every recorded state. That covers 14 of the first 26 attempts. It does not prove where the game started, that the
  task's limits were kept, or who played. Dendrology Battle needs its emulator built first.
- **Files that an agent handed in: not yet.** The other 12 attempts were graded on files, such as a picture or a patched ROM.
  You can read the log and the verdict, but the files are not posted, so you cannot grade them again. Where such an attempt
  has a replay, `validate --all` marks it `SKIPPED`, and the short summary counts it as passed. `multi_view` is in
  between: its winning moves can be replayed, but the map it handed in, 92% or 100% right, cannot be checked.
- **The grader does not listen to the agent.** It runs in a container of its own and works from the moves or files alone.
  [Architecture](architecture.md#isolation) has the details, and `probe` tests the limits on your machine.
- **Some of the setup is not recorded:** the version of the package that ran the agent, and the commit of this repository.
  Container images start from tags such as `python:3.12-slim`, which change over time.

## Load the data

From the root of the repository, after `uv sync --all-extras`:

```python
from core.rollouts import load_catalog

for posted in load_catalog().rollouts:
    record = posted.record
    tokens = sum(agent.output_tokens for agent in record.agents)
    print(record.task, record.model, record.effort, record.status, record.verdict.passed, tokens)
```

Pick attempts by capability, model or task, then read what happened step by step:

```python
from core.rollouts import load_catalog

chosen = load_catalog().select(capability="interactive_rule_discovery", model="haiku")
for posted in chosen.rollouts:
    calls = [entry for entry in posted.transcripts()[0] if entry["role"] == "tool"]
    failed = [check.name for check in posted.record.verdict.checks if not check.passed]
    print(posted.record.run_id, len(calls), "tool calls, failed checks:", failed)
```

In other languages, start from `uv run python -m core.cli catalog --json`. [Rollouts](rollouts.md) describes the files, and
[`interfaces/rollout.py`](../interfaces/rollout.py) defines every field.

A failed attempt is often the more interesting one. In `play_visual`, Haiku clicked 25 times, 24 of them without any
effect, and gave up with 175 clicks left. The [playtest notes](playtest-notes.md) are the models' own accounts.

## Run a fair comparison

```bash
uv run python -m core.cli run basic_play_test --model claude-opus-5-6 --effort high
```

This needs Docker and uses your own plan or credits. Before you start, fix the models, the effort and the number of
attempts. Then report every attempt, including the ones that failed. If you post them here, post all of them.

`uv run python -m core.cli check <task>` shows first that the task can be won, and that doing nothing does not win it.
How the isolation works is in [architecture](architecture.md).

## Add a measure

A capability is one entry in [`taxonomy.toml`](../taxonomy/taxonomy.toml), and a benchmark is one file in
[`benchmarks/`](../benchmarks). [Authoring tasks](authoring-tasks.md) covers the task itself, and how to make it hard to
fake.

## Cite

[`CITATION.cff`](../CITATION.cff) has the reference. Name the commit you used too, because tasks and results change.
