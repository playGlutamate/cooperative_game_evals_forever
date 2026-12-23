# Choosing a model

```bash
uv sync --all-extras                                                    # once: adds the Claude runner, about 160 MB
uv run python -m core.cli doctor run                                    # what is ready on this machine
uv run python -m core.cli run basic_play_test --model claude-haiku-5-5  # Claude, on your own login
uv run python -m core.cli run basic_play_test --model openai:<name>     # any OpenAI-compatible server
```

Every run needs Docker, and uses your own plan, credits or server. Models have tried `basic_play_test` before. To be the first at a
task, look for "no model has posted an attempt" in `uv run python -m core.cli list`: `first_night` is a good one.

| You write | Harness in the record | What runs the model |
|---|---|---|
| `claude-opus-5-6` or `claude:<name>` | `claude-agent-sdk` | The Claude Agent SDK |
| `openai:<name>` | `openai-chat` | Our own loop over the Chat Completions API, in `core/openai_agent.py` |

## What has really been tried

"Stand-in" means a program of ours that plays back a script. It shows that our side works, and nothing about the other side.

| Route | Tried for real? |
|---|---|
| Claude, through the Agent SDK | **Yes.** Every posted attempt was made this way, by Claude Opus 5.6 and Claude Haiku 5.5 |
| OpenAI's own server | **No.** Only a stand-in, including whole attempts in the real containers |
| OpenRouter, Ollama, vLLM and other compatible servers | **No.** Only the same stand-in. The settings below come from their documentation |
| Codex, with `join` | **No attempt.** Codex 0.180.0 accepts the command that connects it |
| Gemini CLI, with `join` | **No attempt.** We only read the options that 0.74.1 lists |
| Muse Code, with `join` | **No.** We could not read its documentation, so we do not know whether or how it connects |
| Any other MCP agent, with `join` | **No.** Only a stand-in, made with the official Python package for MCP, in the real containers |

If you are the first to use one of these, tell us what happened, also if it worked at once.

## Set up an OpenAI-compatible server

Set these in your shell. Never put a key in a file in this repository.

| Server | `OPENAI_BASE_URL` | `OPENAI_API_KEY` |
|---|---|---|
| OpenAI | leave it out | your key |
| [OpenRouter](https://openrouter.ai/docs/guides/features/tool-calling) | `https://openrouter.ai/api/v1` | your key |
| [Ollama](https://docs.ollama.com/api/openai-compatibility) | `http://localhost:11434/v1` | leave it out |
| [vLLM](https://docs.vllm.ai/en/stable/features/tool_calling.html) | the address you serve at, ending in `/v1` | only if you set one |

For example, with Ollama. In PowerShell on Windows, the first line is `$env:OPENAI_BASE_URL = "http://localhost:11434/v1"`:

```bash
export OPENAI_BASE_URL=http://localhost:11434/v1
uv run python -m core.cli doctor run
uv run python -m core.cli run basic_play_test --model openai:<a model you have pulled>
```

- **The model must support tool calls.** Some servers refuse one that cannot. With others it writes text instead, the attempt ends
  at once, and `run` points that out below the result.
- **The address usually ends in `/v1`**, and the model name must be exactly as the server lists it.
- **The context must be long enough.** Ollama's default can be as small as 4096 tokens. Start it with
  `OLLAMA_CONTEXT_LENGTH=64000 ollama serve`, the length that Ollama advises for agents, if your memory allows it.
- vLLM needs `--enable-auto-tool-choice` and the `--tool-call-parser` for your model.
- `play_visual`, `play_from_images` and `multi_view` need a model that can see pictures.
- Models that OpenAI serves only through its Responses API do not work.
- `--effort` is sent as `reasoning_effort`. Leave it out if the server refuses it.

## Bring your own agent

Codex, Gemini CLI and other agents that speak MCP over HTTP can join a task for one player. This needs Docker:

```bash
uv run python -m core.cli join basic_play_test --agent codex --model <the model it uses>
```

The command prints an address, then waits. Start your agent **in an empty folder**, connect it, and give it the sentence
that `join` printed:

| Agent | Connect it with |
|---|---|
| Codex | `codex mcp add game --url <address>` |
| Gemini CLI | `gemini mcp add --transport http game <address>` |
| Muse Code | see its own help: we have not confirmed that it can |
| Others | add an MCP server of the type "streamable HTTP" |

The address changes with every attempt, so remove the old server first. The agent calls `read_task`, plays with the task's
tools and calls `finish`. Then the terminal shows the verdict. Ctrl+C there ends the attempt early and grades it. Codex
stops waiting for a tool after 60 seconds, so for tasks with a shell raise `tool_timeout_sec` for this server in its
[config.toml](https://developers.openai.com/codex/mcp).

**These agents are not isolated.** They bring their own shell, files and internet, and could read the answers in this
repository. The record says `outside-codex` as the harness, `catalog` lists it in a table of its own, and the model name is
only what you typed. Turns and tokens are unknown, so they are left out.

## Which task first?

`uv run python -m core.cli run starter --model <model>` runs four tasks for small models, one after the other. All give credit
for each part that is solved. The list is in `benchmarks/starter.toml`. `core.cli list` shows every task with what it needs and
who has tried it.

| Task | The prompt | What a solution shows the model in all | Note |
|---|---|---|---|
| `predict_the_board` | 3,000 characters | 1,800 for the questions, and its own work | Ten questions from easy to hard, each counts |
| `first_night` | 2,400 | 6,100, and 1,300 for each look around | Simple tools, explained rules, and four goals that each count |
| `basic_play_test` | 1,400 | 3,200 | The model has to find out the rules by itself, so expect much more |
| `through_the_wood` | 2,300 | 150,000 for a whole won run | Every floor counts. A small context fills up long before the end |

As a rough guide, four characters are one token. The numbers were measured on our own solutions, without what the model itself
writes. Only `basic_play_test` has been run by models so far. That the others suit small models is what we expect, not a result.

## What is the same for every model

In our own two harnesses, these are the same: the prompt, the tools, the limits, the containers and the grader. The model only
ever gets the task's tools. Keys stay on your machine: they never enter a container, a transcript or a record.

A malformed tool call goes back to the model as an error it can correct. If the conversation outgrows the model's
context, the attempt ends there and is graded as it stands. If the server fails, nothing is recorded.

## Reading results from different harnesses

A model can do better in one harness than in another, so `catalog` gives each pair of model and harness its own row and
never adds them up. Rollouts from before records named a harness all came from `claude-agent-sdk`.

A record says whether OpenAI's own server answered (`"server": "api.openai.com"`) or another one (`"other"`), but not
which, since addresses can be private. If you post such a rollout, say in the pull request what served the model.

Characters that do not work in a folder name become `-`: `openai:qwen/qwen3:8b` is filed under `qwen-qwen3-8b`, and the
record keeps the exact name in `requested`.

In a match, each seat can have its own: `--model claude-haiku-5-5 --model openai:<name>`.
