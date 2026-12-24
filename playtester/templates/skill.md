---
name: is-it-fun
description: Find out whether this game is fun. An agent plays it and thinks aloud, a second one reads all its thoughts, a third suggests changes to the code. Use it when somebody asks for a playtest, for feedback on the game, or what to improve for players.
---

# Is it fun?

Run every command in the folder that holds `playtester.toml`. Do the steps in order. Go on only when you see the success line.
Steps 2 to 4 and 7 start the game, and 4 and 7 reach a model's server. If your sandbox forbids that, ask the person to allow it.

1. **Goals.** Read the game's own code and texts. In `playtester.toml`, under `[goals]`, write one sentence for `short` and one for
   `long`. Each says what the player goes for and when it is reached, in the words of the game: `short = "Water three lamps."`
   A player who has never seen the game must reach `short` in about 5 minutes (60 actions), and `long` in about 30 (300 actions).
   One that is reached in a few actions shows too little. If a round of the game lasts a minute, let `short` be a won round, and `long`
   something that takes several rounds, such as winning three times.
   Do not say how, and name no keys: whether the game explains itself is what we want to learn.
   Success: both lines hold a sentence. Leave them alone if they do already.
2. **Ready.** `playtester doctor`. Success: the first line starts with `ready`. If not, do what each `fix:` says and run it again.
3. **Cost.** `playtester fun --estimate`. It spends nothing. Success: a line with `Estimated cost`. Tell the person this number, and
   that it uses their plan or credits. **Wait for their yes**, unless they have agreed to a cost already.
   If they name a limit, add `--max-cost DOLLARS` to every `playtester fun`: all steps together then stop there. Without a Claude login,
   add `--agent openai:NAME --judge openai:NAME --price IN/OUT`, with a model that the person names and its price in
   dollars for a million tokens.
4. **Playtest.** `playtester fun --yes`. It takes about 10 minutes and can be silent for some of them: run it in the background, or with
   a time limit of 30 minutes. Success: a line that starts with `Improvements:`. If a step fails, do what `Fix:` says and run the same
   command again. It goes on where it stopped and pays for nothing twice.
   For a larger goal and up to 30 minutes of play: `playtester fun --length long --yes`, with a yes of its own. A player that has seen
   enough stops earlier.
5. **Tell the person.** Read `improvements.json` in the folder that the last lines name, and `taste.json` beside it. Say what the
   player enjoyed and what bothered it, in its own words, then the improvements as a numbered list. Give the path of
   `report.html`. **Let the person choose** what to change.
6. **Change the game.** Make only the chosen changes. Success: the game's own tests pass, and `playtester doctor` says `ready`.
7. **Compare.** After a new yes to the cost: `playtester fun --new --yes`, then `playtester report OLD NEW` with the names of the two
   folders in `.playtester/runs/`. For each change, its `check` in `improvements.json` says what to look for. Say what became better,
   what became worse, and what one playtest cannot tell. Then go back to step 5 with the new list.

What a model says about itself is not a measure of fun, and one playtest is one opinion. Say so.
Never write or change a report, a quote or a score by hand. Never put a key into a file. Do not commit `.playtester/`.
