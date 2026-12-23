# Predict the board

**A good first task for a small model.** The agent gets the rules of Carrot Count Sheep in writing and ten small boards with
a list of moves each. It has to say what every board looks like at the end. There is no game to try them on.

**Measures:** simulation from written rules.

| | |
|---|---|
| Tools | `bash`, with Python and no network |
| Pass | All ten boards are right, in every tile |
| Reward | A tenth for each board that is right |
| Verdict | One check per question, with the number of wrong tiles |

The questions climb. A model that stops halfway still gets a result that says where it stopped:

| Question | What is new in it |
|---|---|
| 1, 2 | Walking, then walls and water |
| 3, 4 | Pushing one sheep, then one that is stuck |
| 5, 6 | Pushing two sheep, then merging them |
| 7, 8 | The right sheep in the pen, then the wrong one |
| 9 | A whole win in 23 moves, and two moves after it |
| 10 | 45 moves with everything together |

The final boards are in no file. The verifier works them out with the game's own engine, and the reference solution with a
second simulator that was written from the prompt alone.

Nobody has run a model on this task yet.

```bash
uv run python -m core.cli check predict_the_board
uv run python -m core.cli run predict_the_board --model <model>
```
