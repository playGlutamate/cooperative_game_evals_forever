# First night

**A starter task for small models, in Deeproot.** The agent plays through eight simple tools. The rules, the recipes and the
danger are all explained. It has to do the right things in the right order, and be shut in before dark.

**Measures:** planning with given rules.

| | |
|---|---|
| Tools | `look` (free), `walk`, `mine`, `place`, `craft`, `attack`, `eat`, `wait` |
| Goals | `wood`, `workbench`, `stone_tools`, `first_night` |
| Pass | All four goals |
| Reward | A quarter for each goal, in any order, so an attempt that dies in the night still shows how far it got |
| Verdict | One check per goal, with the steps, the health and whether it was alive |

Every attempt gets the same world, seed 5. We chose it because the night matters there: a player who does nothing dies at
step 465, and one who makes the tools but stays in the open dies at step 507. In the solution the player digs in, and comes
out of the night unhurt.

`walk` finds the way and `mine` goes on until the block breaks, using only what a player may see. The session writes down
every single step of the engine, and the verifier plays them all again.

Building a bot that plays the whole game is another task: [`build_the_bot`](../build_the_bot). Nobody has run a model on this
one yet.

```bash
uv run python -m core.cli check first_night
uv run python -m core.cli run first_night --model <model>
```
