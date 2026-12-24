# Who plays, and what you get back

```bash
playtester run --agent random                          # free, no account: finds crashes and dead ends
playtester run --agent claude-haiku-5-5                # a Claude model, with your login or ANTHROPIC_API_KEY
playtester run --agent openai:<name>                   # OpenAI, or any server that speaks its API
playtester run --estimate                              # what it may cost, and nothing else
playtester report                                      # opens the last report
```

## Kinds of player

`--player` says what the player is like. Repeat it, and they play at the same time, each in a game of its own.

| | |
|---|---|
| `first-timer` | Has never seen the game. The one you get if you say nothing |
| `completionist` | Wants to see everything |
| `breaker` | Does things in the wrong order, too often and with odd values |
| `impatient` | Leaves when nothing new happens |
| `colour-blind` | Gets your pictures as somebody with deuteranopia sees them, roughly |
| `my-player.md` | Your own: a text file that describes the player |

The random player ignores the kind, except that a `breaker` uses more extreme values.

## Limits

Each player has at most 60 actions and 15 minutes, and the whole run at most one dollar. Change that with `--max-actions`,
`--max-minutes` and `--max-cost`, or under `[agent]` in `playtester.toml`. The tool keeps the limits, not the model. When one is
reached, the player can still write its review.

Before a model is asked anything, `run` prints an estimate and wants a yes, or `--yes`. For a model whose price we do not know,
give it: `--price 2.50/10` is dollars for a million tokens in and out. A server on your own machine counts as free.

Money is kept a little differently by the two routes. With `openai:`, no request is sent that would not fit into what is left, going by
the size of the ones before. With Claude, the Agent SDK stops after the turn that reaches the limit, so that turn can go a little over.

## Which model really answered

A server can answer with another model than the one you asked for, when the first is overloaded for example. So `report.json` has both
for each player: `agent` is who was asked, and `answered_by` lists every model that answered, as its server names it. `taste.json`
and `improvements.json` say the same of the judge and of the feedback agent. An empty list means that the server did not say.

**If a different Claude model answers, the step stops at once.** The player's record is kept, with the reason as its `problem`, and
`result.ok` is false in Python, so nobody counts it by mistake. A judge or a feedback agent hands in nothing. An alias such as `opus`, a
date or `[1m]` behind the name is the same model. Servers that speak OpenAI's API name their models as they like, so there the
name is only written down.

## Only some models

A game can say which models may play it, and which may judge it and suggest changes:

```toml
[agent]
model = "claude-sonnet-5-6"
allowed = ["claude-sonnet-5-6", "claude-opus-5-6"]

[judge]
model = "claude-opus-5-6"
allowed = ["claude-opus-5-6"]
```

Everybody else is refused before the game starts and before anything is paid, whether the name comes from a flag, a plan, Python or our
own defaults. No flag goes round it: whoever may change the file changes the list. Without `allowed`, everybody may. `random`,
`script:` and `replay:` use no model, so they always may.

The list also holds for who really answers. An answer from a model that is not on it stops the step, and one from a server that does
not name its model does not count. An agent that plays over `playtester mcp` brings a model that we cannot see, so the list does
not cover it.

## Your email address stays out of it

Claude Code tells its model the email address of the account it runs on, and we found no switch against that. A game that asks for a name
or an address could get yours. So a player with a model cannot type an address into the game that the game has not shown: the
action is refused before it reaches the game, and the player is asked to make one up at `example.com`. In what it says, thinks and
writes, such an address becomes `[an email address]`. This does not see an address that is typed letter by letter or spelled out in
words, so look through a report before you pass it on.

## How it feels

During the session each AI player says how much it enjoys the game and how confused it is, from 0 to 1: at the start, about every five
actions, when it wins, loses or sees a crash, and at the end. The report draws a curve for each player and links the best, the worst and
the most confusing moment to their pictures. You can add scales of your own:

```toml
[agent]
feelings = ["enjoyment", "confusion", "tension"]
feelings_every = 5
feelings_when = "during"    # or "after": neither told nor asked about feelings until its play is over
```

These are a model's words about itself. Use them to find moments worth a look and to compare runs, not as a measure of fun:
we found no study that shows that a model's score agrees with what people feel. The random player has no feelings, and an answer that did not come is counted, not guessed.

## The report

Everything is in `.playtester/runs/<run>/`:

- **`report.html`** is one file with the pictures inside. It opens from disk, works on a phone, and can be mailed.
- **`report.md`** fits into a pull request.
- **`report.json`** is for programs. `playtester report --schema` prints its JSON Schema.
- `transcript.jsonl` and `frames/` hold every action, text and picture, and the game's hidden `state`. The players do not see that.
- `bugs/1.txt` holds the actions that lead to a crash.

What the tool measured and what a player said are never mixed. **A crash is tried again** with the same actions and without a model. The
report says how often it came back, and gives a shortened list of actions. To see whether it is mended:

```bash
playtester run --agent script:.playtester/runs/<run>/bugs/1.txt
```

If the same players have played the game before, the report begins with what has changed since then. `playtester report OLD NEW` compares
any two runs. With one or two players a difference can be chance.

`run` ends with 0 if the playtest was made, 1 if the game crashed or hung or a replay differs, and 2 if there was no playtest,
as when the model used no tool at all. After Ctrl+C it ends with 130, and the report covers what was played until then.

With `--replay`, or `replay = true` under `[agent]`, the report also says whether the same actions give the same game again. It is off by
default, and only for games that [promise it](../adapters/plain/README.md#the-rule-replay).

## Your own agent plays

`playtester mcp` offers the game to any agent that speaks MCP. Add it once, in your game's folder:

```bash
claude mcp add playtester -- playtester mcp
codex mcp add playtester -- playtester mcp
gemini mcp add playtester playtester mcp
```

Cursor and others take this in their own settings file: `{"mcpServers": {"playtester": {"command": "playtester", "args": ["mcp"]}}}`

Then say: *"Playtest my game and tell me what confused you."* This needs `pip install "cooperative-game-evals-forever[mcp] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever"`. Such an agent uses its own plan,
which we cannot see or limit, and it could have read your code, so the report says that.

## Servers that speak OpenAI's API

Set these in your shell, never in a file of the game:

| Server | `OPENAI_BASE_URL` | `OPENAI_API_KEY` |
|---|---|---|
| OpenAI | leave it out | your key |
| OpenRouter | `https://openrouter.ai/api/v1` | your key |
| Ollama | `http://localhost:11434/v1` | leave it out |
| vLLM | the address you serve at, ending in `/v1` | only if you set one |

The model must support tool calls. If it only ever writes text, `run` says that it used no tool at all, and ends with 2. vLLM needs
`--enable-auto-tool-choice` and the `--tool-call-parser` for your model. A model that cannot see pictures plays on with the game's text
alone. Ollama's memory is short by default:
start it with `OLLAMA_CONTEXT_LENGTH=64000 ollama serve`.

## What was tried

On Linux, in December 2026:

| | |
|---|---|
| Claude, through the Agent SDK | Yes, with Claude Haiku 5.5 and Claude Sonnet 5.6, also with a login and no key |
| Two Claude players in one co-op game | Yes, with Claude Haiku 5.5, in a small Python game |
| Claude Code, over MCP | Yes, with Claude Haiku 5.5 |
| Codex 0.180.0, over MCP | The program yes, with a stand-in for its model |
| Servers that speak OpenAI's API | Only a stand-in of ours |
| Gemini CLI, Cursor | No. The lines above come from their documentation |
| Windows, macOS | No |
