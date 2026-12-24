# Playtest a Roblox game

An agent plays your place while you test it in Roblox Studio: it reads what is around it, walks, jumps, and does the actions that you
name. Afterwards you get its notes and how it felt.

> **Not yet tried in Roblox Studio.** Studio runs on Windows and macOS only, and this was written on Linux. [What was tried and what
> was not](#what-was-tried) is below, with a checklist of ten minutes. If you have Studio, you may be the first.

**What it cannot do**, so that you know before you start:

- A person must press Play. There is no playtest on a server or in GitHub Actions.
- No pictures: Roblox gives a game's scripts none. The agent plays by text.
- Your game does not stand still while the agent thinks, which takes some seconds for each move. Games of quick reactions suit it badly.
- Only in Studio, in your own place. In a live game the adapter does nothing, and Roblox blocks such connections there.

## Your first playtest

Your game must be kept in files with [Rojo](https://rojo.space). In the folder of `default.project.json`:

```bash
playtester init
```

It copies the folder `Playtester` and adds one line to `default.project.json`. Then:

1. In Studio, open **File > Experience Settings > Security** and switch on **Allow HTTP Requests**.
2. In `Playtester/Playtest.server.luau`, write what your game is about, and name its actions (below).
3. Start `rojo serve` and connect Studio to it, as you always do.
4. `playtester run --agent random`. When it says so, press **Play** in Studio. This one has no opinion and costs nothing. Without
   `--agent random`, a model plays.

When the playtest is over, press Stop, if Studio does not stop by itself.

**Without Rojo**: create a Folder `Playtester` in ServerScriptService, with a ModuleScript `Playtester` and a Script `Playtest` in it, and
paste the two files. `playtester run` prints a line for Studio's command bar. Paste it there each time, before you press Play.

## Name your actions

`Playtest.server.luau` is yours: `init` never changes it again.

```lua
local Playtester = require(script.Parent.Playtester)
local Shop = require(game.ServerScriptService.Shop)

Playtester.start(function(play)
	play.about = "Collect 100 coins before the round ends. Faster boots help."
	play:walking()

	play.text = function(player)
		return `You have {player.leaderstats.Coins.Value} coins. The shop sells boots for 10.`
	end
	play.status = function(player)
		return if player.leaderstats.Coins.Value >= 100 then "won" else "playing"
	end
	play:action("buy", "Buy a thing from the shop", {
		thing = Playtester.choice("What to buy", { "sword", "boots" }),
	}, function(said, player)
		if player.leaderstats.Coins.Value < 10 then
			return false, "You need 10 coins."
		end
		Shop.buy(player, said.thing)
		return true
	end)
	play.reset = function(seed)
		Shop.newRound(seed)
	end
end)
```

| | |
|---|---|
| `play.about` | What a player reads first: the goal and the controls |
| `play:walking()` | Adds `walk_to`, `jump` and `wait` |
| `play.text` | What a player can know now, in words. Never a secret: the agent reads it. Without it: where it stands, its health, the `leaderstats`, and the names and places of what is near |
| `play.status` | `"playing"`, `"won"`, `"lost"` or `"over"` |
| `play.state` | A table for the report. The agent does not see it |
| `play:action(name, description, arguments, act, how)` | `act` returns `false` and a sentence if it cannot be done. `how` may be `{ lasts = 2 }`, or `{ isDone = function(player) ... end }` to wait until something is over |
| Arguments | `Playtester.choice`, `.text`, `.number`, `.whole`, `.flag`, and `.optional(...)` round one of them |
| `play.available` | The names of the actions that work now, for a player |
| `play:event("...")` | Tells everybody what just happened, or one player with a second argument |
| `play.reset` | How to start again. Without it, you press Stop and Play when asked |

Errors of the server's scripts go into the report by themselves. Those of LocalScripts do not.

## Several players

Write `play.players = 2` in `Playtest.server.luau`. In Studio's **Test** tab, choose a local server with 2 players and start it, in place of
Play. One agent plays each: `playtester run --mode co-op`, or `--mode multi` if they play against each other. All act at the same moment.
For a game with turns, `play.turn` returns the players who may act.

The agents are called `player1` and `player2`. The name of your Roblox account is not sent.

## See it with Roblox's own tools

Studio has an MCP server of its own, which can take pictures of the screen and press keys. A coding agent such as Claude Code can use it
beside `playtester mcp`: that one for the pictures, ours for the actions, the feelings and the report. Switch it on in Studio's Assistant.

## What was tried

| | |
|---|---|
| Tried on Linux | The module itself in a real Luau runtime (Lune 0.10), over a real connection to `playtester`: actions, refusals, errors, two players, turns, the end. Roblox's own classes are stand-ins there that we wrote |
| Tried with Rojo 7.6 | What `init` writes builds, and a running `rojo serve` brings the address into the place and takes it out again |
| Read in summaries of Roblox's documentation, not tried | That Studio allows the connection (`CreateWebStreamClient`), and blocks it in live games |
| **Not tried** | Roblox Studio itself, on any system |

### The checklist, for somebody who has Studio

About ten minutes, in a copy of a place. Tell us which line failed, with the red text of the Output window:
[open an issue](https://github.com/playglutamate/cooperative_game_evals_forever/issues).

1. `playtester init`, `rojo serve`, connect. In the Explorer, ServerScriptService has a folder Playtester with a ModuleScript and a Script.
2. Press Play without `playtester`. Your game is as always, and the Output says nothing of playtester. Stop.
3. `playtester play --listen`. In the Explorer, `PlaytesterConnect` appears in the folder.
4. Press Play. The terminal says that the game has started and what can be done. If not, look for `playtester:` in the Output.
5. Type `walk_to x=10 z=10`. The character walks, and the text names its new place.
6. Type `jump`. It jumps.
7. Type `quit`. Does Studio stop by itself, or does the Output say that you can press Stop?
8. With `play.players = 2` and a local server of two players: `playtester run --agent random --mode co-op`. Both characters move.

Where we are least sure: the events `Opened`, `MessageReceived`, `Closed` and `Error` of a WebStreamClient and what they pass on; whether
`Humanoid:MoveTo` and `Humanoid.Jump` from the server move a player's own character; and `StudioTestService:EndTest`.

## For a coding agent that sets this up

1. Run `playtester init --yes` in the folder of `default.project.json`.
2. Read the server's scripts. Find the goal, how a round is won, lost and started again, and what a player does.
3. Fill in `Playtester/Playtest.server.luau`: `about`, `text`, `status`, `reset` and up to eight actions, which call the game's own functions
   on the server. Never put into `text` what a player cannot see. Never edit `Playtester.luau`.
4. You cannot press Play. Ask the person to do steps 1, 3 and 4 of `Your first playtest`, and wait: `playtester run` waits ten minutes.
5. Never publish the place, and never use an account or a live server for a playtest.
