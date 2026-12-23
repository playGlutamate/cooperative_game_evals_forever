# Deeproot: the rules

You wake beside a sick sapling. Gather, craft, live through the nights, dig down to the Rootworld and defeat the
worm that is eating the roots. Bring what it guarded back up, and the tree blooms.

## The goal

Nine milestones count, strictly in this order. One that is met early waits for those before it.

| | Milestone | Reached when |
|---|---|---|
| 1 | `wood` | the first log is in your inventory |
| 2 | `workbench` | you craft a workbench |
| 3 | `stone_tools` | you craft a stone pick |
| 4 | `first_night` | you are alive at the first dawn, step 760 |
| 5 | `iron` | you smelt the first ingot |
| 6 | `armour` | you wear the iron helm, plate and boots |
| 7 | `rootworld` | you stand below the deeprock |
| 8 | `boss_down` | all four galls are cut and the Gnaw is dead |
| 9 | `bloom` | the heartseed has grown into the great tree |

Only `bloom` wins. You have one life and 12,000 steps. A better run has more milestones, then fewer steps.

## The world

64 x 48 x 64 blocks. `x` grows to the east, `z` to the south and `y` upwards. The surface is near `y` 28, coal lies
below it and iron below `y` 24. Two layers of deeprock at `y` 14 and 15 seal off the Rootworld. A living root,
which nothing can cut, leads from the sapling down to the worm's lair. Each quarter of the Rootworld hides one
**gall**. They feed the worm, and it comes out only when the last of them is cut.

A day lasts 800 steps and starts in the morning. It is night from step 360 to step 760, and so on.

## Actions

Every action costs one step, even one that cannot be done. `message` then says why. An action that makes no sense,
such as an unknown block, is a `ValueError`.

| Name | Arguments | |
|---|---|---|
| `move` | `dir`: `north` `south` `east` `west` | One block. Climbs one block and falls any distance |
| `mine` | `at`: `[x, y, z]` | One step of work. Repeat it until the block breaks |
| `place` | `at`, `block` | Under your own feet it lifts you by one |
| `craft` | `item` | |
| `attack` | `id` of a creature | Once in 3 steps. Without `id` it strikes the nearest |
| `eat` | `item` | |
| `plant` | | Gives the heartseed to the sapling, from close by. The tree then grows for 60 steps, and nothing can hurt you |
| `wait` | | |

All arguments are optional. Without `at`, the target is the block in front of you. Reach is about 4 blocks from the
eyes, and a block can be mined only if one of its sides is open. The best tool you carry is used by itself.
All numbers, recipes and blocks are in `deeproot/blocks.py`, and all rules in `deeproot/engine.py`.

## Danger

- **Hunger.** Food falls by 1 every 80 steps. Meat, berries and glowcaps feed you, and cooked meat
  feeds you best. You heal while food is at least 12 and starve at 0.
- **Husks** rise at night and in dark caves, and crumble in the sun. Torches keep them from rising nearby.
- **Falls** of more than 3 blocks hurt, and so does ember, the glowing liquid of the Rootworld.
- **The Rootworld's air** wounds anyone who does not wear all three pieces of armour. Rootlings hunt there.
- **The Gnaw** circles, charges at where you stood, and is stunned after a charge. Only an iron sword hurts it, and
  its stunned head takes double. It heals while you are out of the Rootworld.

## Two players

`Game(seed, players=2)` puts two players into one world. Everything above holds, and also:

- **Both or neither.** If one dies, the game is lost for both. `armour` counts when both wear all of it. Ore gives
  two pieces.
- **The worm's shell is closed.** It opens only while a player holds the **heartroot**, the glowing part of the root
  in the lair, and only to the sword of the *other* player. Blows through the open shell count double. `hold` works
  from 2 blocks away, lasts one step, and leaves the shell open for that step and the next.
- **One pair of hands.** If both hold in the same step, the root throws both off: the shell stays shut, and both have
  slipped.
- **Hands slip** after 30 steps of holding. They can hold again when `strain` is back at 0; it falls by 1 for each
  step without holding.
- **Talking.** Any action can carry `"say"`, a text of up to 60 characters. The partner reads it in its next
  observation, and it stays readable until you say something else.
- `observe(player)` also has your number `player` (0 or 1), `strain`, `slipped`, and `partners`: the place, health,
  `act` and last words `said` of the other. Wherever they are, but not what they carry or see.

One step of the world is one action by each, player 0 first.

## For programs

`DeeprootEnv` in `deeproot/env.py` is the standard `GameEnvironment`. Its state is the seed and every change since.
For training, use `Game` in `deeproot/engine.py`: `step(name, args)` does not copy the state.

`observe()` is what a player may know: its own numbers, creatures within 16 blocks, the sapling's place, and every
block within 8 blocks sideways and 6 up or down, ore behind rock included. `blocks.cells` has one letter for each
block, in the order of `y`, then `z`, then `x` fastest, from `blocks.origin`. The letters are in `blocks.py`.
