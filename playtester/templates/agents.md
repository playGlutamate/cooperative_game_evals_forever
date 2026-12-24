<!-- playtester: start. `playtester init` writes this part again, so put your own text outside it. -->
## Playtest this game

`playtester` lets an agent play this game and report what was fun and what was confusing. Run every command from the folder that
holds `playtester.toml`.

**Is it fun, and what should we change?** Follow the skill in `.agents/skills/is-it-fun/SKILL.md`. It covers the whole way: a goal, a
playtest of up to 5 or 30 minutes, a judge, and suggestions for the code. The steps below are for a playtest alone.

1. `playtester doctor`. Success: a line that starts with `ready`. If not, do what the output says and run it again.
   If the command is not found, run `uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever"` first.
2. `playtester run --agent random`. It presses random buttons: no account, no cost. Success: the last line names a report.
3. `playtester run --estimate` says what a playtest by a model costs at most, and starts nothing. **A model uses the person's plan or
   credits. Tell them the number and ask them first.** Only after their yes: `playtester run --yes`. It can be silent for minutes, so
   give it a long time limit or run it in the background.
4. Read `report.md` in the folder that the last line names, and look at the pictures it points to. Tell the person first what was
   confusing, with the picture, and how enjoyment and confusion (from 0 to 1) went up and down. These are a model's words about
   itself, not a measurement.

**Several players in one game, or many playtests:** write `plan.toml` and run `playtester schedule plan.toml`. With a model in
`agents` it costs money, so step 3 counts here too: it needs the person's yes, and then `--yes`.

```toml
[[playtest]]
game = "."                        # the folder with playtester.toml
mode = "co-op"                    # or "multi", if they play against each other, or "single"
agents = ["random", "random"]     # one for each player; such as "claude-haiku-5-5"
max_actions = 40
```

If it says that the game is for one player, its players have no names yet. The table under "Which games" on
https://github.com/playglutamate/cooperative_game_evals_forever/tree/main/playtester says what to add for each engine.

To play it yourself, use the tools of `playtester mcp` if you have them. Play as somebody who has never seen the game: do not read
its source code first, and note what confuses you at the moment when it does.

- `playtester.toml` holds the settings. The game names its actions through the adapter that `init` copied; `playtester.toml` and
  the adapter's own README.md say where.
- Never write or edit a report by hand, and never put a key into a file.
- Do not commit `.playtester/`.
<!-- playtester: end -->
