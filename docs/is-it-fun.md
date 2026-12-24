# Is it fun?

Paste one prompt into a coding agent, and it sets up your game, has it played, and comes back with a list of changes to choose from.
It works in your game's own folder. You need [uv](https://docs.astral.sh/uv/), and a Claude login or `ANTHROPIC_API_KEY`. For other
models: `playtester fun --agent openai:<name> --judge openai:<name> --price 2.50/10`, see [who plays](../playtester/README.md#who-plays).

## The one prompt

Open Claude Code or Codex in the folder of your game and paste this:

```text
Find out whether my game is fun. The game is in this folder.
If the command `playtester` is missing, install it:
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever"
Then run `playtester init`, show me what it would write, and write it with `playtester init --yes`.
One of the files that it writes is .agents/skills/is-it-fun/SKILL.md. Follow it from its first step to its last.
Tell me what a playtest costs, and wait for my yes.
```

## What happens then

1. Your agent reads the game and writes two goals into `playtester.toml`: a short one, for up to 5 minutes of play, and a long one, for
   up to 30.
2. It tells you what everything may cost, and waits for your yes.
3. **A player** that has never seen your code plays towards the goal. On the way it thinks aloud about eight things: clear goal,
   control, feedback, challenge, curiosity, pace, delight, and whether it would go on.
4. **A judge** reads the whole session and marks each moment of curiosity, joy, confusion, frustration and so on. Every mark carries
   the player's own words, and one whose words are not in the record is thrown away.
5. **A feedback agent** reads the judge's marks and your code, and suggests changes, each with the files to touch and how to check it.
6. You choose. Your agent makes the changes, has the game played once more, and compares the two.

## By hand

```bash
playtester init                      # once
playtester fun --estimate            # what it may cost. Spends nothing
playtester fun                       # up to 5 minutes of play, then the judge and the suggestions
playtester fun --length long         # up to 30 minutes of play
playtester fun --max-cost 2          # never more than this, in dollars, for all steps together
playtester fun --new                 # play again, after a change
playtester report OLD NEW            # what is different
```

If a step fails, type the same command again. It goes on where it stopped, and pays for nothing twice. Each step is also a command of
its own: `playtester run --taste`, `playtester judge`, `playtester improve`.

`playtester run --taste --reflect-every 5` asks the player to reflect after every five actions. Without the number it is eight.
To have every playtest think aloud, write it into `playtester.toml`:

```toml
[agent]
taste = true
reflect_every = 8
```

`playtester fun` always thinks aloud, every 8 actions in a short playtest and every 15 in a long one.

The goals look like this. Say what to reach, not how: whether your game explains itself is what you want to learn.

```toml
[goals]
short = "Water three lamps."
long = "Light the whole valley before the first snow."
```

A larger game has more than two parts worth playing. Give each a goal with a name of its own:

```toml
[goals.first_night]
text = "Live through the first night."
max_actions = 120
max_minutes = 10
env = { START_AT = "dusk" }    # what your game's program finds in its environment, to start in the right place
```

`playtester fun --goal first_night` plays it, and so do `playtester run --goal first_night` and `goal = "first_night"` in a `plan.toml` or a
`Playtest`. `goal = "all"` there plays each of them by itself, and `playtester play --goal first_night` lets you try one. How a part
starts is up to you: by `env`, by a `command`, `url` or `python` of its own instead of the one under `[game]`, or by a `seed`. A `reset`
has to come back to that start. The limits, `max_cost` among them, can be left out. The player of a named goal hears only its text, or nothing if you leave `text` out, and `report.json` names the
goal, so a run is compared with the last one that had the same goal. `playtester fun --no-improve` stops after the judge, which
leaves out the dearest step.

When a player wins or loses such a part, it is told that this is not the game's own ending, and so is the judge. Else both marked games
down for an ending that they never had.

To choose who plays and who judges for good, or to let only some models do it: [only some models](../playtester/agents/README.md#only-some-models).

**5 and 30 minutes are upper limits.** A playtest also ends when its actions or its money run out, or when the player says that it is
done. The player is asked to go on after a loss and after the goal, and to say so if it would rather stop. In our runs it
always ended early all the same, see below. So `long` means a larger goal and more room, not half an hour of play.

## Let the judge see the game

By itself, the judge reads words only. If your game has pictures, it can look at some of them too:

```toml
[judge]
pictures = 8    # at most so many. 0, as long as you say nothing
```

Or for one reading: `playtester judge --pictures 8`. It gets the last picture, those of the strongest moments, and others spread evenly over
the session. Beside each one it reads what the player had just done. Each verdict then also names the pictures behind it. What
the judge sees itself, such as a text that runs out of its box and that the player never spoke of, stands under `observations` in
`taste.json` with its picture, the place in it and the criterion, and the report shows it. Code checks that the picture exists, but not
what is said about it. The model must be able to see pictures. One costs about as much as 4,000 to 7,000 characters of text, and the estimate counts it.

A judge that sees judges differently from one that does not. Compare only runs that were judged in the same way.

## Judge by your own criteria

The judge goes by eight criteria that fit most games. Yours may stand for something else. Write a file beside `playtester.toml`:

```toml
# criteria.toml
against = "A calm game for ten minutes in the evening. Nobody should ever feel hurried."
ours = true    # the eight as well. Leave it out to go by yours alone

[[criterion]]
name = "calm"
title = "Calm"
look_for = "High: the player takes its time, and says so. Low: it hurries, or fears to miss something."
anchors = [
  { score = 0.2, means = "It hurries most of the time", example = "I have no time to look around" },
  { score = 0.8, means = "It lingers without a reason to" },
]
```

```toml
# playtester.toml
[judge]
criteria = "criteria.toml"
```

Or for one reading: `playtester judge --criteria criteria.toml`. Only `name` and `look_for` have to be there. `group` is a word of yours to sort
them by: nothing here reads it. Scores go from 0 to 1. The player is not told about these criteria.

`taste.json` keeps the criteria as the judge got them, their `fingerprint`, and what the judge cost. **Compare the scores of two runs only if
the fingerprint is the same**: after any change to the file, the judge was asked something else. Keep the pictures the same too.

## What it took us

Comet Garden is a small three.js game that had never seen `playtester`. Each row is one fresh Claude Code session with the prompt above
and a limit of 2 dollars for the playtest. Claude Haiku 5.5 played, and Claude Opus 5.6 judged and suggested.

| Who set it up | From the prompt to the suggestions | Of that, the player | Suggestions |
|---|---|---|---|
| Claude Haiku 5.5 | 3 min 52 s | 75 s, 14 actions, reached the goal "Gather three comets." | 5 |
| Claude Opus 5.6 | 4 min 42 s | 110 s, 20 actions, stopped after losing two rounds | 3 |

Neither player came near 5 minutes. After the second one, we changed what is said to the player about going on.

In the first session, the agent then built two of the changes and had the game played again. The second player also fell off the island,
but no longer called it a riddle. The new red rim was one, since nothing explained it. With one player before and one after, both can be
chance.

A long playtest of the same game, to win three rounds, ran for 10 minutes and 120 actions and then reached the limit of money that we had
set: 75 cents for the player. Each action costs more than the one before, because the player reads everything again.

Then two long playtests of Deeproot, a much larger game, each with a limit of 6 dollars. The goal was to live through the first night, to
smelt iron, and to go on towards iron armour. Again Claude Haiku 5.5 played, and Claude Opus 5.6 judged and suggested.

| | The player | Why it ended | Player, judge, suggestions | All steps |
|---|---|---|---|---|
| First | 4 min 57 s, 87 of 300 actions | It lived through the night, found no iron, and wrongly believed that its 30 minutes were nearly over | $0.20, $0.50, $0.96 | 7 min |
| Second | 3 min 18 s, 58 of 300 actions | It had lived through the night and smelted iron, and saw no need to go on | $0.05, $0.38, $1.22 | 5 min |

Between the two we changed one thing: when the player is asked to reflect, it now also hears how many actions and minutes it has used. The
second player did not think that its time was over, though it still counted its actions wrongly, and it was done even
sooner. **No playtest of ours has come near 30 minutes.** For more of the game, write a larger goal.

A whole circle on a larger game, with twelve playtests and their numbers: [Is Deeproot fun?](fun-runs-deeproot.md)

## What it is not

What a model says about itself is not a measure of fun. We found no study that shows that it agrees with what people feel, and one
playtest is one opinion. Use it to find the moments worth a look, and to compare two versions of your game. Then ask people.

**What leaves your machine:** what the player sees goes to the model that plays, its record goes to the judge, with pictures if you want
that, and your game's code goes to the feedback agent. All three run on your own account.

**Not tried yet:** Codex as the agent that sets everything up. It reads the same instructions, from `.agents/skills/`. Its sandbox has
no network at first, so it has to ask you before it can playtest. A ChatGPT login is not enough for the player: that needs a Claude
login or an `OPENAI_API_KEY`.
