# Two bots, one world

An agent gets our trained bot for [Deeproot](../../environment), which wins 188 of 200 worlds when it plays alone. Two
copies of it in one world never win: the last enemy's shell opens only while one player holds the heartroot, and only
to the sword of the other. The agent has to turn the bot into one that can share a fight with its own copy.

**Measures:** multi-agent coordination, and long-horizon bot building. Two processes run the same code, see different
things, and can tell each other 60 characters at a time inside the game.

| | |
|---|---|
| Tools | `bash` in a container with the game's source, the bot and Python 3.12 |
| Collected | The folder `bot/` |
| Pass | The two copies reach `bloom` in at least 17 of 40 hidden worlds |
| Reward | The share of the 40 worlds that they win |
| Metrics | Wins, median steps of the wins, and every game's milestones, steps and problems |

## Does it need cooperation?

One bot alone cannot hurt the enemy, by the rules. For two, we trained four ways of sharing the fight with the same
budget, and let each play 200 worlds that nothing had been chosen by (seeds 13000 to 13199):

| The two bots | Wins |
|---|---|
| know the rules, and ignore each other | 0 of 200 |
| toss a coin for who holds | 35 of 200 |
| have fixed parts, and no words | 61 of 200 |
| **meet first, call for the shell, and hand over** | **111 of 200** |

An earlier version of the rules failed this test: a pair that ignored each other won 20 of 40 worlds against 29 for
the pair that talked, because holding at the same time cost nothing. Now it throws both off.

The pass mark lies between the last two rows. A pair as good as ours passes about 96 times in 100, and one with
fixed parts and no words about 7 times.

## How it is graded safely

As in [Build the bot](../build_the_bot): the game runs in the verifier, and the bots in a second root filesystem as
throwaway users, without the game or the seeds. Here two run at once, so a system call filter also takes away what
two processes could talk through: sockets, shared memory, queues and file locks. Both are asked before either acts.

**Weak spots:** how long a bot takes to answer cannot be hidden from a partner who watches the machine closely. And
the seeds are fixed in a public repository, as in the other two tasks.

The replay has all actions of the best game. `play.py replay <rollout>/replay.json --film film.json` makes the film.

**Spoiler:** `task/solution/` holds our reference pair, [`pair.py`](../../reference_bot/pair.py).

```bash
uv run python -m core.cli check two_bots_one_world
uv run python -m core.cli run two_bots_one_world --model claude-opus-5-6
```
