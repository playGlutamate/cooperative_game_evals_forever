# The best line

Six fights from [Wickerwood](../../environment), with nothing hidden: the agent gets every rule, what each foe will do and the
order of its cards. It has to find the line that wins in time and keeps the most bark. The game itself is not there.
With a shell, the usual way is to turn the written rules into an exact simulator and to search it. An agent of ours did that and
found all six lines at its first try, so this measures careful reading as much as planning.

**Measures:** exact planning. [`through_the_wood`](../through_the_wood) asks for good judgement over a long run under chance.
This one has a single right answer, up to four turns ahead.

| | |
|---|---|
| Tools | `bash`, with Python and no network |
| Collected | `lines.json` |
| Pass | All six fights keep the most bark that is possible |
| Reward | The average: 1 for the best line, one half for winning with less, 0 for anything else |
| Verdict | One check per fight, with the bark kept or what was wrong with the line |

Playing each turn well is not enough. This is the bark that simple players keep, and that the best line keeps:

| Fight | Turns | Greedy | The best single turns | **Best line** | Random lines that win |
|---|---|---|---|---|---|
| 1 | 2 | 19 | 23 | **26** | 55 of 300 |
| 2 | 2 | 27 | 27 | **31** | 6 of 300 |
| 3 | 3 | 27 | 27 | **34** | 72 of 300 |
| 4 | 3 | 17 | does not win | **23** | 14 of 300 |
| 5 | 4 | 17 | 12 | **33** | 20 of 300 |
| 6 | 4 | does not win | does not win | **22** | 5 of 300 |

"The best single turns" is the [baseline](../../baselines) `search`, which plays out one turn at a time and was not told the
turn limit. Of the 1,800 random lines, 2 were a best
one, both in fight 2.

The best line comes from a search of every line. It was done twice, with the game's engine and with a second simulator that
was written from the prompt alone, and both agree. The tests repeat it. In these fights no line ever uses up the cards, so the
unknown order after a shuffle cannot matter.

Nobody has run a model on this task yet.

```bash
uv run python -m core.cli check best_line
uv run python -m core.cli run best_line --model <model>
```
