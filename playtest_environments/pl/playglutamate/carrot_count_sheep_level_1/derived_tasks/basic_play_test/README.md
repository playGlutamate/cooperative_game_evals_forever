# Basic play test

An agent has to win level 1 without being told the rules. It can look at the board and act, and it has 400
actions. The shortest possible win takes 21 (proven by exhaustive search). When it is done it writes a playtest note for the game's author, which
is saved in the rollout under `final_messages`.

**Measures:** interactive rule discovery.

| | |
|---|---|
| Tools | `look` (free) and `act` (1 to 10 actions per call) |
| Pass | The verifier replays the actions from the start in its own container and the level is won |
| Reward | 1 for a win. Otherwise a quarter for each sheep penned at best, so at most 0.75 |
| Metrics | Actions used, undos, restarts, most sheep penned |

The playtest note is feedback, not part of the grade.

**Spoilers:** the rules are in [`environment/`](../../environment) and a winning run is in `task/solution/`. Neither
is in reach of the agent. If you edit the instruction or any message the agent sees, keep it to what is visible
on screen and don't explain how anything behaves.

```bash
uv run python -m core.cli check basic_play_test
uv run python -m core.cli run basic_play_test --model claude-opus-5-6
```
