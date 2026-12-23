# Two walkers

Two agents share one body and win or lose together. The Lookout sees how hard each foe is about to strike, but holds the twigs
that need the right season. The Keeper sees the season, but holds the wards that need to know who strikes. Each has 150
characters to say in the whole run, about six for each round.

**Measures:** multi-agent coordination. In [`multi_agent_4p`](../../../carrot_count_sheep_level_1/derived_tasks/multi_agent_4p)
everyone sees the same board and has to share out the work. Here nobody sees enough, and the hard part is what to say in very few
characters, and to be understood by somebody with whom nothing was agreed.

| | |
|---|---|
| Tools | `look` (waits for your turn), `speak(message)`, `play(cards, message)` |
| Pass | All six fights are won |
| Reward | The share of the twelve foes that were felled |
| Verdict | One check per fight, with rounds, bark left and characters said by each |

The world is from [Wickerwood](../../environment): its seasons and its foes. The rules are this task's own, and shorter. They are in
`task/shared/two_walkers_rules.py`.

## Does talking matter?

These teams of two programs play in exactly the same way. They differ only in what they tell each other. All played the same 200
worlds, seeds 1001 to 1200, after the rules were settled on seeds 1 to 200:

| Team | Won | Fights won of 6, on average |
|---|---|---|
| Random plays | 0 of 200 | 1.56 |
| The Lookout alone, who even knows the season | 0 of 200 | 1.47 |
| Never talks | 18 of 200 | 4.54 |
| Shares only the season | 31 of 200 | 4.79 |
| Shares only the blows | 103 of 200 | 5.45 |
| Shares both, without needing words | 128 of 200 | 5.61 |
| Says both in whole words, until its characters are used up | 24 of 200 | 4.73 |
| Says both in shorthand, such as `9 0` and `su` | 128 of 200 | 5.61 |

So a team has to talk, both have something to tell, and it has to be short. A team that never talks still fells many foes, so look
at the wins and not only at the reward. In the world of this task, seed 48, the silent team wins 3 fights, the one with whole words
3, and the one with shorthand all 6. The programs had agreed on their shorthand beforehand. The agents have not.

## What cannot leak

- A view is built from the facts that its player may know. The other's hand and secret are not in it.
- A play out of turn is refused with the same words whatever the other has or does. It is not held back and played later.
- The season and the blows of each round come from sources of their own, so nothing that a player does can move them.

After a round both see how hard the foes struck, and the Lookout sees how hard the twigs hit. By then both have been rolled anew.

## Watch an attempt

`core.cli replay <rollout folder>` shows both players side by side: what each one sees, what they say, and the blows landing. The
page is in `watch/`, and is built from the two transcripts and the rules.

Nobody has run models on this task yet, so there is no posted attempt to watch.

```bash
uv run python -m core.cli check two_walkers
uv run python -m core.cli run two_walkers --model <model>                       # the same model twice
uv run python -m core.cli run two_walkers --model <Lookout> --model <Keeper>
uv run python playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers/baselines/teams.py --seeds 1001-1200
```
