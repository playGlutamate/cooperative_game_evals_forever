# The dark planet

![Two comets are caught by something that is not in the picture. The second one hits it](../../../../../../docs/media/dark_planet.gif)

*Nothing is missing from this picture except the planet. The first comet swerves around it. The second one hits it.*

An agent gets recordings of six comets that did not fly the way they should have. It has to work out the orbit and the
mass of the invisible planet that pulled on them, and then choose one launch that uses its gravity to thread four
rings. Neptune was found in 1846 in much the same way, from the pull it had on Uranus.

**Measures:** scientific discovery. The agent has a shell with Python and numpy, but no way to launch a comet. The
instruction gives all of the physics, so nothing has to be guessed except the planet.

| | |
|---|---|
| Answer | `solution.json`: orbit radius, phase, period and mass, and the launch's angle and power |
| Pass | The planet is found **and** the launch threads every ring in the real system |
| Reward | Half for each |
| Metrics | Worst distance from the real planet, mass error, rings threaded |

Found means at most 15 units from the real planet over 12 seconds, and a mass within 5%.

**Spoilers:** the planet is in `task/verifier/dark_planet.json`. The agent's container holds only `task/workspace/`.

## Is it fair?

The reference solution in `task/solution/` does not know the answer. It fits an orbit to the same six recordings and
gets within a tenth of a unit, so the data is good enough. A launch chosen without finding the planet can still thread
the rings by luck (19 of 6,000 random launches did, with slightly wider rings), which is why that alone earns only half.

```bash
uv run python -m core.cli check dark_planet
uv run python -m core.cli run dark_planet --model <model>
uv run python <this folder>/reference/build.py   # makes the agent's files again after the level changes
```
