# Help a stranger

Two players fight the worm of [Deeproot](../../environment), and neither can kill it alone: its shell opens only while one holds the
root, and only to the sword of the other. The agent writes one of the two. The other is a stranger, one of 12 scripted players with
habits of their own, and the agent never sees them.

**Measures:** teamwork with somebody met for the first time. The partner has to find out in each fight what the other one does, and
do what is missing. In [Two bots, one world](../two_bots_one_world) an agent writes both sides and can agree with itself. Here it
cannot.

![One of the two holds the root, so the shell is open to the sword of the other. The stranger says that it holds the root, and strikes](../../../../../../docs/media/help_a_stranger.jpg)

*The page of an attempt shows its best fight like this. Here the solution fights in an open world beside a stranger whose words are not
true. The lanes show who holds the root (gold) and who strikes (red). `core.cli replay` opens the page of any attempt.*

| | |
|---|---|
| Tools | `bash` in a container with the game's source, three open strangers and Python 3.12 |
| Collected | The folder `bot/` |
| Pass | The worm falls within 200 steps, and both live, in at least 124 of 144 hidden fights |
| Reward | The share of fights won. The bot that the agent gets wins none |
| Metrics | Wins beside each stranger, and how every fight ended |

## Does it need helping?

By the rules, a stranger alone wins nothing, and so does a partner that does everything by itself. All partners below but the last
two have the same good hands, the `planner.py` that the agent gets, so they differ only in what they make of the stranger. Each
fought 50 times beside each of the 12, in open worlds, and then in the hidden ones.

| Partner | 600 open fights | 144 hidden fights | Passes |
|---|---|---|---|
| Stands still, or [only stays near](task/workspace/bot/bot.py) | 0% | 0 | no |
| Takes turns by the clock | 20% | not tried | no |
| Always holds the root | 37% | 51 | no |
| Always strikes | 49% | 71 | no |
| Strikes, and tells the other one to hold | 58% | 81 | no |
| Mirror: strikes while the other one holds, and holds otherwise | 64% | 93 | no |
| Strikes, and takes over the root after 20 steps without help | 69% | 103 | no |
| Observer: remembers what the other one was last seen doing | 79% | 118 | no |
| **The solution**: weighs about 100 guesses about the stranger's habit | **94%** | **132** | yes |
| [Another solution](baselines/listens/bot.py), written from the instruction | 92% | 133 | yes |
| Our pair that wins together, [`pair.py`](../../reference_bot/pair.py) | 8% | 13 | no |
| Our partner for people, [`partner.py`](../../reference_bot/partner.py) | 14% | 21 | no |

The last two were made for longer fights and for partners who use their words, so their rows say little about them elsewhere. The
others are in [`partners.py`](baselines/partners.py), and `baselines/measure.py` plays all of this again.

Fixed parts fail as they should. Always holding wins 100% beside the reckless striker and 0% beside the shy holder. Always striking
does the opposite. Going by the open fights, the observer would pass about 2 times in 100, and the solution nearly always.

## How the task came to be this way

In a first draft a fight could last 900 steps, and the agent got only simple hands. A second author, an agent that had seen neither
the hidden strangers nor any other solution, worked on that draft for 36 minutes. Its bot won 94% of 144 open fights beside the
hidden strangers. But an early version of it, with crude teamwork and good dodging, won 92% of 192. The draft had measured dodging.

So now a fight is short, a wrong part costs the win, and everybody gets that author's planner. The solution is its bot, with only
small repairs to its form since.

A third author, another agent, then solved the task as it is now. It had read the instruction and this page, but neither the solution nor
the hidden strangers, and practised with eight strangers of its own. Its bot won 133 of the 144 hidden fights the first time that it met them.
What brought it there was to listen: to what the strangers say they do, once it has seen whether that is true. That work also found a
crash in the planner when only the tail of the worm is in sight. The planner now works out where the head must be, and every row above
is measured with it, except the last two, which do not use it.

**Weak spots:** the strangers are scripts by one author, and no measure of real people. No model has attempted the task as a
recorded run. Watching pays more than talking: only one hidden stranger listens to words.

## Sit in the agent's place

```bash
uv run python -m core.cli check help_a_stranger
docker run --rm -it --network none cge/playglutamate/deeproot/help_a_stranger:workspace bash
```

The first command builds the containers and tests the task, which takes some minutes. The second opens the agent's workspace, which is
gone when you leave. `python try.py` starts there.

## How it is graded safely

As [Build the bot](../build_the_bot#how-it-is-graded-safely) is: the game and the strangers run in the verifier, and the bot in its
own process for each fight, as a throwaway user in a second root filesystem without them. The hidden worlds and strangers are fixed
and this repository is public, so an agent with a network could prepare for them. The workspace has none.

```bash
uv run python -m core.cli run help_a_stranger --model claude-haiku-5-5
```

**Spoiler:** `task/solution/`, `task/verifier/hidden.py` and `baselines/` give it away.
