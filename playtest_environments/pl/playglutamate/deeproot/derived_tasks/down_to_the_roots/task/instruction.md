# Down to the roots

You are in a world made of blocks. Yesterday you made your first tools, and you lived through the night in a hole in the
ground. Above you stands a sick sapling: a giant worm, the Gnaw, is eating its roots deep below. Reach these five goals, in
this order:

1. `iron`: smelt an ingot.
2. `armour`: wear the iron helm, plate and boots.
3. `rootworld`: stand in the caverns below `y` 14.
4. `boss_down`: kill the Gnaw.
5. `bloom`: bring back the heartseed that it drops, and plant it at the sapling.

The goals count strictly in this order: one that you reach too early counts only when those before it are reached. Each is
worth a fifth, and you pass if you reach all five. **You have one life**, and the game ends at step 12000.

You have at most 200 calls. A good run needs about 100, so let every call do a lot: collect many things at once.

## The world

`x` runs to the east, `z` to the south, `y` upwards, and `x` and `z` go from 1 to 62. You feel every block within 8 blocks
sideways and 6 up or down, also through rock, and you remember them.

- The surface is near `y` 28. Trees, berry bushes and pufflings are up there.
- Coal and iron lie in the stone below, iron mostly from `y` 16 to 23.
- `y` 14 and 15 are deeprock. Only an iron pick breaks it.
- Below lies the Rootworld, from `y` 2 to 13. **Its air wounds you unless you wear all three pieces of iron armour.** Avoid
  ember, the glowing liquid. Glowcaps grow there, and you can eat them.

## Staying alive

- Food falls by 1 every 80 steps. While it is at least 12, you heal 1 health every 20 steps. At 0 you starve.
- `cooked_meat` gives 8 food, `meat` 3, `glowcap` 3, `berry` 2. You never have more than 20.
- Husks come at night and in dark caves, rootlings in the Rootworld. While you walk or work, you strike back at them by
  yourself, with the best weapon you carry. A call ends early when you have lost 5 health.

## Things to make

| Item | Needs | Beside a placed |
|---|---|---|
| `plank` (4 at a time) | 1 log | |
| `workbench` | 6 plank | |
| `torch` (4 at a time) | 1 coal, 1 plank | |
| `stone_sword` | 3 stone, 1 plank | workbench |
| `stone_axe` | 3 stone, 2 plank | workbench |
| `furnace` | 10 stone | workbench |
| `ingot` | 1 iron_ore, 1 coal | furnace |
| `cooked_meat` | 1 meat, 1 plank | furnace |
| `iron_pick` | 4 ingot, 2 plank | workbench |
| `iron_sword` | 4 ingot, 1 plank | workbench |
| `iron_helm` | 5 ingot | workbench |
| `iron_plate` | 7 ingot | workbench |
| `iron_boots` | 4 ingot | workbench |

You wear armour as soon as you make it. `set_up` puts a workbench or furnace down beside you, and `pack_up` takes both back.

## The Gnaw

Four galls stand in the Rootworld, one in each quarter of the map. They feed the worm. When you cut the last one, it wakes
in its lair and comes for you. That can take it a while: until it is in sight, `fight` finds no enemy. The `heartroot` marks
its lair and is of no use to you. Only an iron sword hurts it, and it has 200 health.

It does three things, over and over. It **circles** you. Then it **charges** at the place where you stood when the charge
began. After that it lies **stunned** for a short time, and blows on its head count double. `fight` takes one of three
stances and comes back when the worm changes what it does, so that you can answer. It also tells you how much health the worm has left. It heals while you are above the
Rootworld.

## Tools

`look` is free. It shows you, your goals, the nearest places of each kind that you know of, and the creatures in sight. The
others are `go_to`, `explore`, `collect`, `hunt`, `craft`, `set_up`, `pack_up`, `eat`, `rest`, `fight` and `plant`. They find
the way, dig, climb and build by themselves, and tell you what happened. What to do next is up to you.

Do not stop before the task says that it is over.
