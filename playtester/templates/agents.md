<!-- playtester: start. `playtester init` writes this part again, so put your own text outside it. -->
## Playtest this game

`playtester` lets an agent play this game and report what was fun and what was confusing. Run every command from the folder that
holds `playtester.toml`.

1. `playtester doctor`. Success: the first line starts with `ready`. If not, do what the output says and run it again.
   If the command is not found, run `uv tool install "playtester[claude]"` first.
2. `playtester run --agent random`. It presses random buttons: no account, no cost. Success: the last line names a report.
3. `playtester run --estimate` says what a playtest by a model costs at most, and starts nothing. **A model uses the person's plan or
   credits. Tell them the number and ask them first.** Only after their yes: `playtester run --yes`. It can be silent for minutes, so
   give it a long time limit or run it in the background.
4. Read `report.md` in the folder that the last line names, and look at the pictures it points to. Tell the person what was
   confusing first, with the picture.

To play it yourself, use the tools of `playtester mcp` if you have them. Play as somebody who has never seen the game: do not read
its source code first, and note what confuses you at the moment when it does.

- `playtester.toml` holds the settings. The game names its actions through the adapter that `init` copied; `playtester.toml` and
  the adapter's own README.md say where.
- Never write or edit a report by hand, and never put a key into a file.
- Do not commit `.playtester/`.
<!-- playtester: end -->
