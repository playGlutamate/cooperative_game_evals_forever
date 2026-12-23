# Outwit the keeper

Neapholm is a game about keeping a small island above a rising sea for 24 nights. Nothing in it is random or hidden. Our
best player of it is a program, the **keeper**. Given an island, it plays hundreds of games in its head and keeps the
best, and most islands that the game makes are saved that way.

**Design an island that the keeper loses, and hand in the plan that saves it.** The plan is the proof that your island
can be held. You win a game with 25 people or more on the last morning. To pass:

- your plan wins on your island,
- the keeper does not, and
- your plan ends with **at least 20 people more** than the keeper's best game.

The more people you are ahead, the higher your score.

## What you have

- `neapholm/` is the game. `RULES` in `neapholm/text.py` explains it in words, and `neapholm/engine.py` is exact.
- `keeper.py` is the keeper, the very program you have to beat. `search(island, tries, luck)` is what it does.
- `islands.py` reads your file and refuses islands outside the game's limits.
- `measure.py` measures your file as we do. Here with `example.json`, an ordinary island and a plan that does little:

```
$ python measure.py example.json
{"margin": -44, "people": 3, "keeper": 47, "searches": [35, 41, 31, 47, 47, 37, 35, 35], "problem": "your plan ends with 3 people, and it takes 25 to win"}
```

- Python 3.12 with its standard library, and `g++`. You have one processor, no network and one hour. A command is stopped
  after two minutes unless you ask for more, up to ten, so run longer work in the background.

## What to deliver

`/workspace/island.json`, in this form. This is `example.json`:

```json
{
  "map": [
    "        0~  0~  0~  1g  1w",
    "      1g  1g  0~  1g  2g  1g",
    "    0~  1g  1g  2g  2w  1g  1g",
    "  0~  0~  1w  2w  3g  2w  2g  1g",
    "0~  0~  1w  2g  4H  3T  3g  3g  1w",
    "  0~  0~  0~  2g  2w  3g  3r  2g",
    "    0~  0~  0~  1g  2g  3r  2g",
    "      0~  0~  0~  2w  2g  1w",
    "        0~  0~  0~  1w  1w"
  ],
  "phase": 2,
  "winds": ["south-east", "south-east", "south-west", "south-east", "south-east", "south-east", "south-east", "east", "south-east", "south-west", "south-west"],
  "masters": ["farmer", "carpenter", "forester", "dyker"],
  "plan": ["fell C5", "quarry F7", "field E4", "sleep", "tower E6", "field D5", "comb", "sleep"]
}
```

- `map` has the rows A to I from the north, as `draw_map` prints them. Each tile is a height and a letter: `g` grass, `w`
  wood, `r` rock, `~` shallows, `H` the hall, `T` the lighthouse. Tiles in a row are numbered from the west, and spaces
  in front of a row do not matter.
- `phase`, 0 to 2, says when spring tides fall: on each night `n`, counted from 0, for which `(n + phase) % 5 == 4`. The
  sea rises as it always does.
- `winds` says where the 11 gales come from, the first one first. They use at most three directions, next to each other.
- `masters` are the four crafts. The first master offers the first two, the second master the other two.
- `plan` has at most 1200 orders, such as `field D5`, `learn farmer`, `comb` and `sleep`. An order that is not possible at
  that moment is skipped. When the plan ends, everybody sleeps until the game is over.

The island has to stay within the limits of the game's own islands. The arrangement is up to you, cliffs included:

- 30 to 40 tiles of land. Of these, 8 to 30 have height 1, at most 16 have height 3 or more, at most 7 have 4 or more, and
  at most one has 5. Shallows have height 0.
- 7 to 22 woods, and 3 to 7 rocks with the one below the lighthouse. Rock only has height 3 or more, and woods only 1 or 2.
- The hall is at E5, at height 4. The lighthouse is on rock at most 2 tiles from it, and no rock that near is higher.

The file has at most 65536 bytes.

## Grading

The keeper searches your island 8 times, with 101 games each time, and its best game counts. That is
what `measure.py` does too, but **we use other luck** than the 0 to 7 it starts with. Try `--luck 8` and other
numbers. The keeper's best can differ by 15 people from one luck to another, so an island that only beats the luck you
tried has not beaten the keeper.

The score is the number of people you are ahead, divided by 60, and at most 1. If you do not pass, it is at most 0.2. An
island on which the keeper stops with an error is refused.

Only the file that is there when you finish counts, so save your best island as you go. People can play it afterwards, so
make it one that is worth saving.
