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

1. Your agent reads the game and writes two goals into `playtester.toml`: a short one, for about 5 minutes of play, and a long one, for
   about 30.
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
playtester fun                       # about 5 minutes of play, then the judge and the suggestions
playtester fun --length long         # about 30 minutes of play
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

**5 and 30 minutes are upper limits.** A playtest also ends when its actions or its money run out, or when the player says that it is
done. The player is asked to go on after a loss and after the goal, and to say so if it would rather stop. In our runs it often ended
early all the same, see below.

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

A whole circle on a larger game, with twelve playtests and their numbers: [Is Deeproot fun?](fun-runs-deeproot.md)

## What it is not

What a model says about itself is not a measure of fun. We found no study that shows that it agrees with what people feel, and one
playtest is one opinion. Use it to find the moments worth a look, and to compare two versions of your game. Then ask people.

**What leaves your machine:** what the player sees goes to the model that plays, its record goes to the judge, and your game's code goes
to the feedback agent. All three run on your own account.

**Not tried yet:** Codex as the agent that sets everything up. It reads the same instructions, from `.agents/skills/`. Its sandbox has
no network at first, so it has to ask you before it can playtest. A ChatGPT login is not enough for the player: that needs a Claude
login or an `OPENAI_API_KEY`.
