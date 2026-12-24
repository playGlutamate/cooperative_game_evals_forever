# playtester

**Point an AI agent at your game, and it tells you what was fun and what was confusing.**

For games made with Godot, Unity, MonoGame, Unreal or anything else. You stay in your game's own repository. The agent plays
like a new player: it sees the screen or the text that you show, picks actions, and then writes you a note, with pictures.

## Your first playtest

In the folder of your game:

```bash
uv tool install "playtester[claude]"    # or: pip install "playtester[claude]"
playtester init
playtester doctor
playtester run
```

- **`init`** finds out which engine your game uses, writes `playtester.toml`, copies a small adapter into your game, and prints
  the one thing that is left for you to do. It never changes a file that you already have without asking.
- **`doctor`** starts your game, tries one action and says `ready`, or what is missing and how to fix it.
- **`run`** lets an agent play. It uses your Claude login or `ANTHROPIC_API_KEY`. Before it starts, it says which model plays and
  what that costs at most, and asks. Then it prints each move. At the end it prints where the report is.

Then open `.playtester/runs/<run>/report.html`, or type `playtester report`:

- what was fun, what was confusing, and where the agent got stuck, each with the picture of that moment,
- whether it won, lost or gave up, and after how many actions,
- every action and every picture, to step through.

**No account?** `playtester run --agent random` presses buttons at random. It writes no opinion, but it finds crashes and dead
ends, and costs nothing.

## Which way fits your game

| | What you do | What the agent gets |
|---|---|---|
| **Adapter**: Godot, Unity, MonoGame, Unreal | Nothing at first. Later, name your game's actions in 10 to 30 lines | Pictures, keys and mouse, then your own actions and text. Your game waits while the agent thinks |
| **Screen**: any Linux build or web page | Nothing. Give the command or the address | Pictures, a keyboard and a mouse, like a person |
| **Python** | Give an object with `reset`, `act` and `observe` | Whatever that object says |

Start with the screen if you only want to look. Take the adapter if you want good reports.

```bash
playtester init --screen ./build/MoonGarden.x86_64    # a program
playtester init --screen http://localhost:8000        # a web page
```

Each engine has its own page: [Godot](adapters/godot/README.md), [Unity](adapters/unity/README.md),
[MonoGame](adapters/monogame/README.md), [Unreal](adapters/unreal/README.md). An engine that is not in the list needs a socket and
JSON: [the protocol](PROTOCOL.md) is one page, and `playtester conformance` checks your work.

## Settings

`playtester.toml` is short, and `init` writes it:

```toml
[game]
engine = "godot"
command = ["godot", "--path", "."]

[agent]
model = "claude-haiku-5-5"
max_actions = 60
ask = "Was it clear how to water a seed?"    # optional: what you want to know
```

## Play it yourself, or let your coding agent play

```bash
playtester play                      # you, with the same view and actions as the agent
playtester run --model openai:<name> # OpenAI, or any server that speaks its API
playtester mcp                       # any agent that speaks MCP
```

For Claude Code: `claude mcp add playtester -- playtester mcp`. Then say: *"Playtest my game and tell me what confused you."*
`init` also leaves a short text in `AGENTS.md`, so that a coding agent in your repository knows how to do all this.

## In a container

A container keeps the agent's game apart from your machine, and has a screen where your server has none:

```bash
playtester run --container
```

It needs Docker. The first time it builds an image, which takes some minutes.

## In your tests

```python
import playtester


def test_the_first_level_can_be_won():
    with playtester.open_game() as game:  # reads playtester.toml
        seen = game.reset(seed=7)
        for direction in ["up", "up", "right"]:
            seen = game.act("move", {"direction": direction})
        assert seen.status == "won"


def test_random_buttons_do_not_crash_it():
    report = playtester.run(agent="random", max_actions=200)
    assert not report.crashed
```

## On GitHub

`playtester init --github` writes a workflow that runs only when somebody asks. Add the label `playtest` to a pull request, and
the random player leaves a comment with its report, without any model credits. The label `playtest-with-model` lets an AI agent
play with the key that you saved as a secret. A pull request from a fork never gets a key.

## What leaves your machine

Only what the agent sees, and only to the model that you chose. `playtester` itself sends nothing anywhere. In a build that you
ship, the adapter does nothing: it opens a connection only if the variable `PLAYTESTER_ADDRESS` is set.

Apache-2.0. It is part of [Cooperative Game Evals Forever](https://github.com/playGlutamate/cooperative_game_evals_forever).
