# The strange island

A bot plays the whole of [Deeproot](../../environment) by itself, on islands where the book is wrong. Every island has its own recipes,
picks, food and dusk, and nobody tells the bot. It has to try things, read what the game says about them, and play on with what it
has learned.

**Measures:** learning while acting. Trying costs something here: a wrong craft loses everything that was put in. So the program
has to choose small tests, draw the right conclusions and plan a long game around what it does not know yet. The rules of the hidden islands
are new, so no search beforehand finds them.

It is step 7 of [the ladder](../../../../../../docs/models.md#the-ladder), before [Build the bot](../build_the_bot): the agent starts with working hands and a
command that tells what happened, and not with an empty file. That order is our judgement, and not measured.

| | |
|---|---|
| Tools | `bash` in a container with the game's source, the strange rules, a bot for the normal game, `try.py` and Python 3.12 |
| Collected | The folder `bot/` |
| Pass | The bot reaches `bloom` on at least 20 of 40 hidden islands |
| Reward | The share of the last five milestones reached across the 40 islands |
| Metrics | Wins, and for every island the milestones, steps, spoiled crafts and problems |

What can differ, and by how much, stands in the [task text](task/instruction.md). A test compares it with the program.

## Does it need finding out?

All bots below but the first have the same hands: they walk, dig, hunt, plan and fight in the same way, and learn which pick and which food
is no good. They differ only in what they make of a spoiled craft. Each played the same 200
open islands, numbers 2000 to 2199:

| Bot | Won | Reward | Milestones of 9 | Passes |
|---|---|---|---|---|
| [The bot that the agent gets](task/workspace/bot/bot.py), with the normal recipes | 0 of 200 | 0.00 | 1.1 | never |
| By the book: the normal recipes, again and again | 0 of 200 | 0.00 | 1.1 | never |
| The normal materials, as much as any island asks for | 0 of 200 | 0.00 | 1.5 | never |
| All guesses in turn, the smallest first | 0 of 200 | 0.01 | 2.2 | never |
| All guesses in turn, with the largest amounts | 9 of 200 | 0.17 | 4.5 | never |
| **The solution**: tests with one of each, and reads the answer | **135 of 200** | **0.72** | 7.5 | 99 times in 100 |
| Is told the rules, which no submitted bot can be | 149 of 200 | 0.79 | 7.8 | always |

"Passes" is worked out from the wins. A bot that wins half of its games passes 56 times in 100, one that wins 40% 13 times. Most of what the solution
still loses is lost to husks and not to wrong beliefs: the bot that is told everything loses to them too.

On the 40 hidden islands the solution won 25, once, after the pass mark was fixed.

**Why the reward leaves out the first four milestones.** Trying all guesses in turn, without a thought, reaches 4.5 of the 9. Counted in full,
that would be a reward of 0.5 for not learning anything. Of the last five it reaches 0.17. The summary of an attempt still tells all nine.

**How the price of a wrong try was found.** At first it cost one of each material. Then trying all guesses in turn won 7 of 16 practice islands and
the bot that reads the answers 8, so there was no puzzle. Now it costs all that was put in. That was changed on the practice islands (0 to 99), before
the task was tested on 200 others (1000 to 1199). The limits for building it were fixed before any game: the lazy ways under 20%, a bot that adapts
over 50%, one that is told over 70%. They won 4%, 73% and 81.5% there. The bots were then written anew, and the table is from islands that neither had seen.

No model has attempted the task yet. The solution took its author, an agent who knew the engine and the bot well, about 300 lines on top of the given ones and two
rounds of repair, so a strong model may find it easy.

## Watch it find out

```bash
uv run python playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_island/watch/page.py
```

![A keeper stands at a furnace. Above it: spoiled, no coal or plank in an ingot, more log. Beside it a notebook lists what each thing takes, with crossed-out materials, numbers and question marks](../../../../../../docs/media/strange_island.jpg)

No Docker, key or account. The film of one life opens with a notebook beside it. Question marks become numbers, and what has no place in a recipe is
crossed out. At the end, or whenever you ask, the true rules stand beside it. The notebook holds what follows from the tries and from
what the game said. What a bot thought is not recorded.

Without a number it shows island 4242, the world of all our films, chosen before anybody had seen how it ends. The bot does not win
that one, and the page says how it ended only when the film gets there.
`--island 4` ends well, and is the one in the picture. `--bot <folder>` shows a bot of yours. The page of an attempt looks the same, with the best of its
40 games and the results of all.

## Play it yourself

```bash
uv run python -m core.cli play strange_island
```

It opens an island with rules that nobody has told you either. Choose a thing, put materials in with + and −, and read the answer. The
notebook fills up beside the game, or under the workbench on a phone. The hints say what to aim for and what you have found out, and
never what the book says. The true rules are not sent to the page before the game is over. For a certain island, start `watch/play.py --seed 4`.

## Sit in the agent's place

```bash
uv run python -m core.cli check strange_island
docker run --rm -it --network none cge/playglutamate/deeproot/strange_island:workspace bash
```

`python try.py --island 4` there tells the story of one island:

```
    30  workbench from 1 log: too little log
    89  workbench from 8 log: made
   197  stone_pick from 1 stone, 1 plank, 1 dirt: dirt has no place in it, too little stone, too little plank
   249  stone_pick from 6 stone, 3 plank: made
```

## How it is graded safely

As [Build the bot](../build_the_bot#how-it-is-graded-safely) is: the game and its rules stay in the verifier, and the bot runs in its own process for
each island, as a throwaway user in a second root filesystem. Two things are particular to this task:

- **The rules cannot be worked out from the world.** The world and the rules of a hidden island come from two random numbers that have
  nothing to do with each other. The bot is told neither.
- **Nothing passes from one island to the next.** A filter for system calls, the one of [Two bots, one world](../two_bots_one_world), closes shared memory,
  queues and the like. It would not help much, since every island is drawn anew.

[`graders/run_hostile.py`](../../graders) sends bots that look for the rules, and for what an earlier bot has left, through the real containers. With the filter
switched off, the second one does find shared memory, a queue and a semaphore, so the test can fail.

**Weak spot:** the hidden islands are fixed and this repository is public. An agent with access to the network could prepare for them; the
workspace has none.

`baselines/measure.py` plays the table again, in about half an hour on four cores.

**Spoiler:** `task/solution/` and `baselines/` hold bots that do it.

```bash
uv run python -m core.cli run strange_island --model claude-opus-5-6
```
