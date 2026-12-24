# Bring your own agent

Codex, Gemini CLI, OpenCode, Crush, Kimi Code, Qwen Code, Mistral Vibe, or any other agent that speaks MCP over HTTP can
attempt a task for one player. You need Docker and an agent that is logged in. **It uses your own plan or credits.**

## Four steps

1. In this repository, start a task. The command prints an address, then waits:

   ```bash
   uv sync --all-extras    # once
   uv run python -m core.cli join predict_the_board --agent codex --model <the model it uses>
   ```

2. Open a second terminal in a **new, empty folder**, not in this repository, which holds the answers.
3. Connect your agent to the address with its recipe below, and start it.
4. Give it the sentence that `join` printed. The first terminal then shows how it went, and where the record is.

Good first tasks are `predict_the_board`, `safe_till_dawn` and `first_night`. `uv run python -m core.cli list ladder` shows the way up.

The address is new for every attempt. Do step 3 again each time: it replaces the old one.

## Recipes

Put the address that `join` printed in the place of `ADDRESS`.

### Codex

```bash
codex mcp add game --url ADDRESS
codex
```

Without a person at the screen: `codex exec --skip-git-repo-check "<the sentence>"`.

### Gemini CLI

```bash
gemini mcp add --scope user --trust --transport http game ADDRESS
gemini --skip-trust
```

Without `--scope user` it refuses to add anything in a new folder. `--trust` lets it use the game without asking each time,
and `--skip-trust` lets it use MCP servers in a folder that it does not know.

Gemini CLI stops an agent that seems to go in circles, but in a game it is normal to do the same thing five times. Turn that
off in `~/.gemini/settings.json`, beside what is there: `"model": {"disableLoopDetection": true}`.

### OpenCode

Write this to `opencode.json` in the empty folder, then start `opencode`:

```json
{"mcp": {"game": {"type": "remote", "url": "ADDRESS", "timeout": 660000}}}
```

### Crush

Write this to `crush.json` in the empty folder, then start `crush`:

```json
{"mcp": {"game": {"type": "http", "url": "ADDRESS"}}}
```

### Kimi Code

Write this to `~/.kimi-code/mcp.json`, then start `kimi`:

```json
{"mcpServers": {"game": {"url": "ADDRESS", "toolTimeoutMs": 660000}}}
```

### Qwen Code

```bash
qwen mcp add --trust --transport http game ADDRESS
qwen --approval-mode default
```

### Mistral Vibe

Add this to `~/.vibe/config.toml`, then start `vibe`. Do not use `vibe mcp add`: it expects a login that `join` does not have.

```toml
[[mcp_servers]]
name = "game"
transport = "streamable-http"
url = "ADDRESS"
```

Vibe asks before it uses a tool. `vibe --auto-approve` does not ask, but then it does not ask about its own shell either.

### Muse Code

**Not tried.** We could not install it. From what its [documentation](https://dev.meta.ai/docs/muse-code/extending) says, as
far as a search engine showed it to us, this belongs in `~/.config/muse/settings.json`:

```json
{"schema_version": 1, "mcpServers": {"game": {"type": "streamable-http", "url": "ADDRESS"}}}
```

### Any other agent

Add an MCP server with the name `game`, the type "streamable HTTP" (some say "http" or "remote") and the address. It needs no
login and no headers. If you can choose how long a tool may take, choose eleven minutes.

## What was tested

On 23 December 2026, on Linux, with no account: **no real model has played this way yet.** We installed each agent, followed
its recipe, and pointed it at a program of ours that plays back a script in place of the model. So the agent itself, its MCP
connection, `join`, the containers and the grader were real, and the decisions were not. Each agent got one prompt on the
command line. Nobody has clicked through their screens, or logged in.

| Agent | Version | `basic_play_test` | `first_night`, 44 calls | `predict_the_board`, with a shell | Gives up on a slow tool after |
|---|---|---|---|---|---|
| Codex | 0.180.0 | played to the end | played to the end | played to the end | 300 seconds |
| Gemini CLI | 0.74.1 | played to the end | played to the end, without loop detection | played to the end | more than 310 |
| OpenCode | 1.19.6 | played to the end | played to the end | played to the end | 60, or `timeout` |
| Crush | 1.1.0 | played to the end | played to the end | played to the end | more than 310 |
| Kimi Code | 2.9.1 | played to the end | played to the end | played to the end | 60, or `toolTimeoutMs` |
| Qwen Code | 0.31.0 | played to the end | played to the end | played to the end | 300 seconds |
| Mistral Vibe | 3.2.9 | played to the end | played to the end, with `--auto-approve` | played to the end | 60, also with `tool_timeout_sec` |
| Muse Code | | no | no | no | |

The shell of a task allows a command two minutes, and up to ten if the agent asks for it. When an agent gives up earlier, it
can go on playing, but does not see what the command printed. Most tasks never come near that.

aider is missing because its package says nothing about MCP servers.

If you try one with a real model, tell us what happened, also if it worked at once.

## If it does not work

| You see | Do |
|---|---|
| `join` keeps waiting | The agent did not connect. Ask it which tools the server `game` has. It should name `read_task` |
| The agent talks about the game but does nothing | It did not get permission. Look for a question on its screen |
| It works, but the result is empty | It used its own shell. Tell it to use only the tools of `game`. Several agents have a `bash` of their own |
| It stops early | Ctrl+C in the first terminal ends the attempt and grades it as it stands |

## How the result counts

**These agents are not isolated.** They bring their own shell, files and internet, and could read the answers in this
repository. The record says `outside-codex` as the harness, `catalog` lists it in a table of its own, and the model name is
only what you typed. Turns and tokens are unknown, so they are left out.
