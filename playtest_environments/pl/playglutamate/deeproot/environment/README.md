# Deeproot

You wake beside a sick sapling. Gather, craft, live through the nights, dig down to the Rootworld and defeat the
worm that is eating the roots. Bring what it guarded back up, and the tree blooms.

An original block-survival game: seeded worlds, no display needed, Python's standard library only. Pillow is used
for still pictures. The idea owes a debt to METR's Minecraft Bot tasks; the game, its rules and its creatures are
our own.

![A bot fights the worm underground, then the tree blooms](../../../../../docs/media/games/deeproot.webp)

New here? [Get the repository](../../../../../README.md#try-it) first: three commands. Then run this from its root:

```bash
uv run python -m core.cli play deeproot            # play it in the browser, in 3D
uv run python -m core.cli replay deeproot --learn  # watch how our bot learned to win
uv run python -m core.cli play strange_island      # the same game, but nobody knows the recipes
uv run python -m core.cli train deeproot           # watch one learn the whole game from nothing, in about 20 minutes
```

**[GAME.md](GAME.md) has the goal, the rules and the interface for programs.** In short: nine milestones in a fixed
order, from the first log to the bloom, one life, and 12,000 steps. Only the last one wins.

For programs, without a page:

```bash
uv run python playtest_environments/pl/playglutamate/deeproot/environment/play.py bench
uv run python playtest_environments/pl/playglutamate/deeproot/environment/play.py replay actions.json --seed 3 --film film.json --png end.png
```

**Speed**, measured with `play.py bench` on one core of a cloud machine: about 18,000 steps a second with new
worlds included, and about 40,000 observations a second. A bot's own thinking comes on top.

## Films

`--film` writes a run as one `deeproot-film/1` file, with the start world and every change, for the film player.
[`films/first_win.json`](films) is a real run: the reference bot, before any training, wins seed 23 in 1,435 steps.
The recorded actions lie beside it, and a test plays them again and compares the film.

`films/seed4242_checkpoint*.actions.json` are the untrained, an early and the shipped checkpoint on one world, which
was chosen before anyone had seen it played. `films/seed4242_hand_fight.actions.json` is the untrained bot with the
hand-written fight on the same world. Turn one into a film with `replay FILE --seed 4242 --film film.json`.

`films/seed4242_pair_agreeing.actions.json` and `films/seed4242_pair_knowing.actions.json` are two pairs on that world: one
that talks and wins, and one that ignores each other and loses. `core.cli replay deeproot --pair` shows both.

Code is Apache-2.0.
