# playtester

**Schedule AI agents to playtest your game: alone, against each other, or together. They tell you what was fun and what was
confusing, and how much, from 0 to 1, all the way through.**

For three.js and any other web page, MonoGame, Godot and any Python code. Adapters for Unity, Unreal and Roblox are written, but nobody has
tried them in those editors yet. You stay in your game's own repository. The agent plays like a new player: it sees the screen, presses
keys, and your game waits while it thinks.

```python
from playtester import Playtest, schedule

results = schedule(
    [
        Playtest("games/lamps", agents="claude-haiku-5-5"),  # a folder that `playtester init` has set up
        Playtest("games/duel", mode="multi", agents=["claude-haiku-5-5", "random"]),
        Playtest(Raft, mode="co-op", agents="claude-haiku-5-5"),  # a Python class of your own
    ],
    parallel=4,
    max_cost=2.0,  # dollars, for all of them together
)

for result in results:
    print(result.name, result.status, result.enjoyment, result.confusion, result.path)
```

## Your first playtest

In the folder of your game:

```bash
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever"
playtester init
playtester doctor
playtester run --agent random
playtester run --agent claude-haiku-5-5
```

The package is called `cooperative-game-evals-forever`, and its command `playtester`. It is not on PyPI yet, so this gives its address. `pip install` takes the same words.
`[claude]` is only for Claude models: `random`, OpenAI and your own server work without it.

If the installation says `does not appear to be a Python project`, the address is an old one: delete `#subdirectory=playtester` from it, also
in the `AGENTS.md` and the workflow that `playtester init` wrote into your game. Or install from the new address, delete the workflow
`.github/workflows/playtest.yml`, and run `playtester init --github` again: it corrects both files.

- **`init`** finds out how your game is made, writes `playtester.toml`, copies a small adapter if your engine needs one, and says what
  is left for you to do. It shows every change to your files and asks first.
- **`doctor`** starts your game, tries one action and says `ready`, or what is missing and how to fix it.
- **`run --agent random`** presses buttons at random. It needs no account and costs nothing. It has no opinion, but it finds crashes.
- **`run`** with a model uses your Claude login or `ANTHROPIC_API_KEY`. It first says what the playtest costs at most, and asks.

The last line names the report. Open it, or type `playtester report`.

## Is it fun? One prompt for all of it

Open Claude Code or Codex in the folder of your game and paste this:

```text
Find out whether my game is fun. The game is in this folder.
If the command `playtester` is missing, install it:
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever"
Then run `playtester init`, show me what it would write, and write it with `playtester init --yes`.
One of the files that it writes is .agents/skills/is-it-fun/SKILL.md. Follow it from its first step to its last.
Tell me what a playtest costs, and wait for my yes.
```

It sets up the game, has it played for up to 5 minutes by an agent that thinks aloud, has a second agent find every moment of joy,
confusion or boredom in its words, and a third one suggest changes to your code. You choose, it builds them, and the game is played
again. By hand it is one command, `playtester fun`, and `playtester fun --length long` gives the player a larger goal and up to 30 minutes.
[How it works](../docs/is-it-fun.md).

## What you get back

- **How it felt.** While it plays, each agent says how much it enjoys the game and how confused it is, from 0 to 1, with a sentence
  that says why. The report draws both as a curve over the session. A click on a point shows the picture of that moment.
- **What was fun, and what was confusing**, each with its picture, and the answer to a question of yours: `--ask "Was the door clear?"`
- **Crashes and errors**, with the actions that led there. In a game for one player they are played again, to see if it happens again.
- **Every action and every picture**, to step through.

The curve is a model's word about itself. Use it to find the moments worth a look, and to compare one version of your
game with the next: `playtester report OLD NEW`. It is not a measure of fun: we found no study that shows that a model's score agrees
with what people feel. [More about players and reports](agents/README.md).

In Python, `result.feelings` is a list with one entry for each time that an agent said how it felt:

```python
{
    "player": "red",
    "action": 12,
    "time": 31.5,
    "enjoyment": 0.7,
    "confusion": 0.2,
    "note": "The jump finally clicked.",
}
```

**Asked part-way, or left alone to go for the goal?** You choose, since a question can also pull a player off course:

```bash
playtester run --feelings-when during   # the default: asked every few actions, and free to say so at any time
playtester run --feelings-when after    # hears nothing of feelings while it plays. Asked about each stretch when it is done
```

The same in Python is `Playtest(..., feelings_when="after")`, and in `playtester.toml` `feelings_when = "after"` under `[agent]`. Numbers
from `after` are memories, and the report says so. Do not compare them with numbers from `during`.

You can add scales of your own: `feelings = ["enjoyment", "confusion", "tension"]` under `[agent]` in `playtester.toml`.

<img src="../docs/media/playtester/how_it_felt.webp" width="800" alt="Two curves for each of two players, red and blue. Enjoyment rises from 0.3 to 0.7. Confusion starts at 0.6.">

*Two players of Claude Haiku 5.5 in a small co-op game made with three.js, each in a browser of its own. It took half a minute and about
two cents. Both noticed a real fault: the counter goes from 2 of 3 straight to "You both win!".*

If your game promises that the same seed and the same actions always give the same game, `playtester run --replay` plays them once more
without a model and says `confirmed`, or at which action it differs. [How a game promises that](adapters/plain/README.md#the-rule-replay).

## Which games

| Your game | For one player | For several players |
|---|---|---|
| **[three.js, or any web page](adapters/web/README.md)** | Nothing. It needs Chrome, Edge or Chromium on your machine | Say how your server starts, see below. Each player gets a browser of its own |
| **Python** | Nothing for a class with ordinary methods, a [Pygame](adapters/pygame/README.md) file, a Gymnasium environment, or a game with `print` and `input` | Give the class `players`, and its methods an argument `player` |
| **[MonoGame](adapters/monogame/README.md)** | Nothing: `init` copies an adapter and changes one line | Name the players and their keys, in about ten lines |
| **[Godot 4](adapters/godot/README.md)** | Nothing: `init` copies an add-on | On one screen, with one line. Not with a server |
| **[Unity](adapters/unity/README.md)** | `init` copies a package. **Not yet tried in Unity itself** | The same |
| **[Unreal](adapters/unreal/README.md)** | `init` copies a plugin. **Not yet tried in Unreal itself** | Not tried yet |
| **[Roblox](adapters/roblox/README.md)** | By text only, and you press Play in Studio. **Not yet tried in Studio** | The same |
| **Any other Linux program** | Nothing: `playtester init --screen ./build/MyGame` | Not tried yet |

In every engine, a few lines that name your game's own actions make better reports. The page of each engine shows how. An engine that is
not in the list needs a socket and JSON: [the protocol](PROTOCOL.md) is one page, and `playtester conformance` checks your work.

**A web game with a server** is one server and a browser for each player:

```toml
[game]
server = "node server.js"
url = "http://127.0.0.1:8080/"
players = ["red", "blue"]
```

**A Python class for two**, with turns:

```python
class Nim:
    """Two players take 1 to 3 stones in turn. Whoever takes the last stone wins."""

    players = ("red", "blue")

    def __init__(self):
        self.stones, self.turn, self.winner = 15, "red", None

    def take(self, player: str, stones: int):
        if not 1 <= stones <= min(3, self.stones):
            raise ValueError("Take 1 to 3 stones.")
        self.stones -= stones
        if self.stones == 0:
            self.winner = player
        self.turn = "blue" if player == "red" else "red"

    def __str__(self):
        return f"{self.stones} stones are left."
```

Try both with `playtester run --agent random --mode multi`. `--mode co-op` is for players who win together.

In a game without turns, all players choose first, and then everything happens at the same moment. So a quick model has no advantage. In
co-op, agents can also talk to each other. One thing to know about a web game with a server: the browsers stand still while the agents
think, and your server does not.

## Many playtests, and regular ones

Write them into a file, `plan.toml`, and start them with `playtester schedule plan.toml`:

```toml
parallel = 4
max_cost = 2.0

[[playtest]]
game = "games/lamps"
agents = ["claude-haiku-5-5"]
runs = 3

[[playtest]]
game = "games/duel"
mode = "multi"
agents = ["claude-haiku-5-5", "random"]
max_actions = 80
```

One playtest that fails never stops the others. For every night at three, a line for `cron`:

```
0 3 * * * cd /path/to/games && playtester schedule plan.toml --yes
```

### Results that stay, and a game that is ready

A run's folder holds every picture, so git ignores it. With `history`, a small JSON file of each result stays in a folder that you
commit with your game. With `[gates]`, you say what must be true before you call the game ready:

```toml
history = "history"            # from this folder: history/<playtest>/<run>.json

[gates]                        # for every playtest of the plan
plays = 2                      # look at the newest 2 plays
wins = 1                       # at least one of them was won
current = true                 # they were played after the last change of the game
without = ["crash", "stuck"]   # findings that none of them may have
at_least = { enjoyment = 0.5 } # the mean of these plays
at_most = { confusion = 0.4 }

[[playtest]]
game = "games/lamps"
name = "first-lamp"
agents = ["claude-haiku-5-5"]
runs = 2
labels = { level = "1" }       # words of your own, kept as they are
gates = { at_least = { clarity = 0.6 } }   # added to those above
```

```bash
playtester schedule plan.toml     # plays, and keeps the results
playtester status plan.toml       # one page: every playtest, its state, container, history and findings
playtester ready plan.toml        # plays nothing: ready or not, and every reason. Ends with 0 only if all are ready
```

- **Only what changed**: `playtester schedule plan.toml --changed` skips every run that already has a whole result for this version of the
  game, by the same players. So the same command also goes on after a stop, and pays for nothing twice. A version is all files in the
  game's folder. If a playtest needs less, or more, say so: `watch = ["games/lamps/level_1", "shared/*.js", "!*.md"]`. This works from
  `cron` or a coding agent, without GitHub Actions.
- `clarity` and the other [criteria](taste/criteria.py) come from the judge, so run `playtester judge <run>` first. It brings the file
  up to date.
- What is not known never passes. A run that broke off does not count, and neither does one by another player than the plan names, such
  as `--agent random`.
- With `goal = "all"`, every named goal has results and a state of its own, and must pass the gates by itself.
- Without `[gates]`, a playtest needs one whole play without a crash, a hang or a failed start.
- In Python: `schedule(playtests, history="history")`, then `playtester.ready(playtests, "history")`.

Models played and judged. Gates find a game that is not ready; they do not prove that one is good.

**To stay with one version of playtester** in your game's repository, name its commit, so that a change in your numbers comes from your
game: write `@<commit>` at the very end of the address in the first command of this page.

**On GitHub**, `playtester init --github` writes a workflow that runs only when somebody asks. Add the label `playtest` to a pull
request, and the random player leaves a comment with its report, without any model credits. The label `playtest-with-model` lets an AI
agent play with the key that you saved as a secret. A pull request from a fork never gets a key.

## Who plays

```bash
playtester run --agent claude-haiku-5-5 --player first-timer --player breaker    # two kinds of player
playtester run --agent openai:gpt-5-mini     # OpenAI, or any server that speaks its API: set OPENAI_BASE_URL
playtester mcp                               # any agent that speaks MCP
playtester play                              # you, with the same view and actions as an agent
```

For Claude Code: `claude mcp add playtester -- playtester mcp`. Then say: *"Playtest my game and tell me what confused you."*
`init` also leaves a short text in `AGENTS.md`, so that a coding agent in your repository knows how to do all this.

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

## Can it be won, and not by doing nothing?

A goal that nobody can reach, or that everybody reaches, says nothing about the player. So give each goal a file with the actions that
win it, one on each line, such as `move direction=up`:

```toml
[game]
command = "./build/night"

[check]
env = { EXACT = "1" }    # optional: only while a solution is played

[goals.first_night]
text = "Live through the first night."
solution = "solutions/first_night.txt"
```

`playtester check` plays every solution, which must win, and then a player who only waits, who must not. It needs no model, takes no
pictures and ends with 1 if something is wrong, so it can guard your repository. `solution` under `[check]` is for the whole game, and
`idle = "wait.txt"` waits in your own way.

## In a container

`playtester run --container` keeps the game apart from your machine: it has no network, and sees only your game's folder. It has a screen
where a server has none. It needs Docker or Podman, and builds an image the first time, which takes some minutes.

## Settings

`playtester.toml` is short, and `init` writes it:

```toml
[game]
engine = "godot"

[agent]
model = "claude-haiku-5-5"
max_actions = 60
ask = "Was it clear how to water a seed?"
```

## What leaves your machine

Only what the agent sees, and only to the model that you chose. `playtester` itself sends nothing anywhere. In a build that you
ship, an adapter does nothing: it opens a connection only if the variable `PLAYTESTER_ADDRESS` is set.

Apache-2.0. It is part of [Cooperative Game Evals Forever](https://github.com/playGlutamate/cooperative_game_evals_forever).
For questions, reach out to PlayGlutamate.
