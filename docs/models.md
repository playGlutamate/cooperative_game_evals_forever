# Choosing a model

```bash
uv sync --all-extras                                                   # once, only for Claude and for `join`: about 160 MB
uv run python -m core.cli doctor run                                   # what is ready on this machine
uv run python -m core.cli run safe_till_dawn --model claude-haiku-5-5  # Claude, on your own login
uv run python -m core.cli run safe_till_dawn --model openai:<name>     # any OpenAI-compatible server
```

Every run needs Docker, and uses your own plan, credits or server. `safe_till_dawn` has the shortest limits: 15 minutes and 40 turns.
No model has posted an attempt at it yet, so you could be the first. **Ctrl+C stops a run and the model with it**, and nothing is recorded.

| You write | Harness in the record | What runs the model |
|---|---|---|
| `claude-opus-5-6` or `claude:<name>` | `claude-agent-sdk` | The Claude Agent SDK |
| `openai:<name>` | `openai-chat` | Our own loop over the Chat Completions API, in `playtester/agents/openai.py` |

## What has really been tried

"Stand-in" means a program of ours that plays back a script. It shows that our side works, and nothing about the other side.

| Route | Tried for real? |
|---|---|
| Claude, through the Agent SDK | **Yes.** Every posted attempt was made this way, by Claude Opus 5.6 and Claude Haiku 5.5 |
| OpenAI's own server | **No.** Only a stand-in, including whole attempts in the real containers |
| OpenRouter, Ollama, vLLM and other compatible servers | **No.** Only the same stand-in. The settings below come from their documentation |
| Codex, Gemini CLI, OpenCode, Crush, Kimi Code, Qwen Code and Mistral Vibe, with `join` | **The programs yes, a model no.** Each played whole attempts, with a stand-in for its model: [what was tested](your-agent.md#what-was-tested) |
| Muse Code, with `join` | **No.** We could not install it. There is [a recipe from its documentation](your-agent.md#muse-code) |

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
uv run python -m core.cli run safe_till_dawn --model openai:<a model you have pulled>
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

## When an attempt ends too early

Below the result, `run` says why the attempt ended and what the model said last. `core.cli read` prints your newest attempt as text, every
step of it, and `core.cli read <folder>` any other one. The model gets only the task and its tools, so nobody tells it to go on.

| What you read | What it often is | What to try |
|---|---|---|
| "a tool call written as text" | The server does not turn the model's calls into real ones | For vLLM, the `--tool-call-parser` of your model. For Ollama, a model that its library marks with "tools" |
| "used no tool at all" | The model does not support tools, or only wrote about the task | Another model |
| "its last answer was empty" | The model thought until the server's limit for one answer | A higher limit on the server, or less effort |
| "cut off the beginning", "context was full" | The context is too short, and the model may have forgotten the task | `OLLAMA_CONTEXT_LENGTH`, as above. With vLLM, `--max-model-len` |
| "tool calls were malformed" | The model often sends wrong arguments | That is the model's own mistake, and part of the result |
| It "stopped by itself" after a sentence such as "Now I will repair it" | It wrote what it wants to do, and did not do it | The same: part of the result |

The hints come from what the replies look like. They can be wrong, and a real server may show something that we have not seen.

## Bring your own agent

Codex, Gemini CLI, OpenCode and other agents that speak MCP can join a task for one player, with the login they already have:
[Bring your own agent](your-agent.md) has a recipe for each.

## Which task first?

`uv run python -m core.cli run starter --model <model>` runs five tasks for small models, one after the other. All give credit
for each part that is solved. `core.cli list starter` shows them with their limits, what earns a part of the score, and who has
tried them.

| Task | The prompt | What a solution shows the model in all | Note |
|---|---|---|---|
| `predict_the_board` | 3,000 characters | 1,800 for the questions, and its own work | Ten questions from easy to hard, each counts |
| `safe_till_dawn` | 1,000 | 2,300 | One mistake to find in a bot of twenty lines. The shortest limits of all: 15 minutes and 40 turns |
| `first_night` | 2,400 | 6,100, and 1,300 for each look around | Simple tools, explained rules, and four goals that each count |
| `basic_play_test` | 1,400 | 3,200 | The model has to find out the rules by itself, so expect much more |
| `through_the_wood` | 2,300 | 150,000 for a whole won run | Every floor counts. A small context fills up long before the end |

As a rough guide, four characters are one token. The numbers were measured on our own solutions, without what the model itself
writes. Only `basic_play_test` has been run by models so far. That the others suit small models is what we expect, not a result.

### The ladder

`uv run python -m core.cli list ladder` shows eight tasks about writing a bot, each a step up from the one before. When a model
passes one, try the next. When it gets nowhere, go one down. An attempt never takes longer or more turns than its limits.

With `--open` it is a page: what each step asks, your own attempts from `runs/` with a link to watch them, and which step to try
next. Like `gallery`, it keeps running until you press Ctrl+C. `--html ladder.local.html` writes the same as one file instead.

| Step | Task | Limits | To read first | What is new |
|---|---|---|---|---|
| 1 | `safe_till_dawn` | 15 min, 40 turns | 4,800 characters | One mistake, and a story that shows it |
| 2 | `night_bot` | 60 min, 150 turns | 10,800 | Several things to add, each found in a lost world |
| 3 | `halfway_bot` | 60 min, 150 turns | 7,300 | Chance: a better bot can look worse |
| 4 | `teach_a_worm` | 120 min, 150 turns | 10,600 | Rules written by hand are not enough: train |
| 5 | `help_a_stranger` | 90 min, 150 turns | 15,800 | A partner with habits that nobody tells |
| 6 | `fix_the_bot` | 120 min, 200 turns | 41,800 | Long code, and no command that says how well it does |
| 7 | `strange_island` | 150 min, 250 turns | 52,700 | Rules that are not in the book, and a price for every try |
| 8 | `build_the_bot` | 240 min, 400 turns | 7,400 | A whole game from an empty file |

"To read first" is the prompt with the files that it points to first and, for steps 1 to 5, two rounds of the task's trial command and
one told game. What the model writes and looks up itself comes on top, and is usually more. No model has posted an attempt at any of
the eight, so the order is what we expect from how they are built.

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
