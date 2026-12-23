# Survive the first night

You wake up in a world made of blocks, with empty hands. Reach these four goals. This is also the easiest order:

1. `wood`: get a log.
2. `workbench`: craft a workbench.
3. `stone_tools`: craft a stone pick.
4. `first_night`: be alive when the sun rises, at step 760.

Each goal counts by itself, and you pass if you reach all four. You have one life.

## Time

Nearly everything takes steps: one for each block you walk, for each blow, and for each thing you place or craft. Trying
something that does not work costs a step too. Night falls at step 360. The task ends at step 760, or when you die.

**At night, husks rise in the dark and hunt you.** Somebody who stands in the open will most likely die. They cannot break
blocks. So before night falls, get to a place that is closed on every side, above you too, and wait there for the morning.

## Places

`x` grows to the east, `z` to the south, and `y` upwards. Your own `y` is the height of your feet. The ground you stand on
is at `y - 1`, and your head is at `y + 1`. You reach about 4 blocks.

A block can be mined only if one of its sides is open, and placed only where it touches a solid block with one of its six sides. If you mine the block under your feet, you fall into the hole. You
can step up one block, but not two. Falling more than 3 blocks hurts.

For example, you stand at `34, 29, 33`. The ground under you is `34, 28, 33`. The place beside your feet to the east is
`35, 29, 33`. If the ground there, `35, 28, 33`, is solid, you can put a block on it.

## Things to make

| Item | Needs | Where |
|---|---|---|
| `plank` (4 at a time) | 1 log | anywhere |
| `workbench` | 6 planks | anywhere |
| `wood_pick` | 4 planks | near a placed workbench |
| `stone_pick` | 4 stone, 2 planks | near a placed workbench |
| `wood_axe` | 3 planks | near a placed workbench |
| `stone_sword` | 3 stone, 1 plank | near a placed workbench |

A workbench works only once you have placed it on the ground. **Near** means at most 4 blocks to the side, and at most 3 above or 2
below your feet. So when you have dug down for stone, climb back up to your workbench, or take a second one with you. Stone lies a few blocks below the grass, and you need a pick
to get it. Dirt can be dug by hand, and so can blight, the
sick ground around the sapling. Dirt, stone, planks and logs can be placed again.

## Tools

`look` is free. It lists the nearest block of each kind, with its place, and draws a small map. The other tools are `walk`, `mine`, `place`,
`craft`, `attack`, `eat` and `wait`. Each one tells you what happened, how much time is left and what you carry. `walk` and
`wait` stop early if you are hurt.

Do not stop before the task says that it is over.
