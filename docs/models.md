# Choosing a model

```bash
uv run python -m core.cli doctor run                                    # what is ready on this machine
uv run python -m core.cli run basic_play_test --model claude-haiku-5-5  # Claude, on your own login
uv run python -m core.cli run basic_play_test --model openai:<name>     # any OpenAI-compatible server
```

Every run needs Docker, and uses your own plan, credits or server.

| You write | Harness in the record | What runs the model |
|---|---|---|
| `claude-opus-5-6` or `claude:<name>` | `claude-agent-sdk` | The Claude Agent SDK |
| `openai:<name>` | `openai-chat` | Our own loop over the Chat Completions API, in `core/openai_agent.py` |

**State of the second one:** tested against a stub server that plays back scripted replies, including whole attempts in
the real containers. Nobody has run it with a real model yet, so there are no results from it. If you do, tell us.

## Set up an OpenAI-compatible server

Set these in your shell. Never put a key in a file in this repository.

| Server | `OPENAI_BASE_URL` | `OPENAI_API_KEY` |
|---|---|---|
| OpenAI | leave it out | your key |
| [OpenRouter](https://openrouter.ai/docs/guides/features/tool-calling) | `https://openrouter.ai/api/v1` | your key |
| [Ollama](https://docs.ollama.com/api/openai-compatibility) | `http://localhost:11434/v1` | leave it out |
| [vLLM](https://docs.vllm.ai/en/stable/features/tool_calling.html) | the address you serve at, ending in `/v1` | only if you set one |

For example, with Ollama:

```bash
export OPENAI_BASE_URL=http://localhost:11434/v1
uv run python -m core.cli doctor run
uv run python -m core.cli run basic_play_test --model openai:<a model you have pulled>
```

- **The model must support tool calls.** One that cannot will write text instead, and the attempt ends at once.
- **The context must be long enough.** Ollama's default can be as small as 4096 tokens. Start it with
  `OLLAMA_CONTEXT_LENGTH=64000 ollama serve`, the length that Ollama advises for agents, if your memory allows it.
- vLLM needs `--enable-auto-tool-choice` and the `--tool-call-parser` for your model.
- `play_visual`, `play_from_images` and `multi_view` need a model that can see pictures.
- Models that OpenAI serves only through its Responses API do not work.
- `--effort` is sent as `reasoning_effort`. Leave it out if the server refuses it.

## What is the same for every model

The prompt, the tools, the limits, the containers and the grader. The model only ever gets the task's tools. Keys stay on
your machine: they never enter a container, a transcript or a record.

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
