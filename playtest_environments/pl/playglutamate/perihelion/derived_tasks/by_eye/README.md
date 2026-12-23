# By eye

An agent plays [Perihelion](../../environment) from pictures alone. It gets no positions, no masses and no calculator,
only the trail of each comet it throws, and has 40 launches to clear three levels.

**Measures:** physical intuition. A good player reads how far a flight missed and which way to correct it.

| | |
|---|---|
| Tools | `look` (free) and `launch(angle, power)`, which shows the finished flight |
| Pass | The verifier flies every launch again in its own container and the third level is cleared |
| Reward | 1 for a win. Otherwise the rings in the best flight of each level, out of 12 |
| Metrics | Launches used, launches per level, levels cleared, best rings per level |

The agent ends with a playtest note, which is saved in the rollout but not graded.

Guessing does not get there. Of random launches, about 1 in 400 clears the first level, 1 in 800 the second and 1 in 2,000
the third.

**Spoilers:** the levels are in `environment/levels/` and winning launches are in `task/solution/`.

```bash
uv run python -m core.cli check by_eye
uv run python -m core.cli run by_eye --model <model>
```
