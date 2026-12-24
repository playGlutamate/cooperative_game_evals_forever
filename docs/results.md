# Results

One attempt per model on every task run so far (two matches in `head_to_head`), Claude Opus 5.6 at high effort and Claude Haiku 5.5 at its default. That
shows that the tasks work, not how the models rank: see [before you compare models](research.md#before-you-compare-models).
Every attempt, won or lost, is in its task's `rollouts/` folder with its full log. [Rollouts](rollouts.md) says how to watch one.

![Passes and minutes per attempt for Claude Opus 5.6 and Claude Haiku 5.5 on every task](media/results.svg)

```bash
uv run python -m core.cli catalog                                       # pass counts, straight from the logs
uv run python -m core.cli replay play_visual --model haiku              # watch an attempt
uv run python -m core.cli run basic_play_test --model claude-haiku-5-5  # make your own
```

Making your own needs Docker, a model, and one more install, `uv sync --all-extras`. It uses your own plan, credits or
server: see [choosing a model](models.md).

The tables below are filled from the tasks and the posted records by `uv run python -m core.cli results`. The words between them
are written by hand.

## Carrot Count Sheep, level 1

![Claude Opus 5.6 wins from screenshots, with only a mouse](media/mouse_only.gif)

*`play_visual`: Claude Opus 5.6 wins from screenshots, with only a mouse.*

<!-- tasks: playglutamate/carrot_count_sheep_level_1 -->

| | Task | Posted attempts |
|---|---|---|
|   | [`add_hole_mechanic`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic)<br>Add holes to a working puzzle game and design a level that needs them. | Claude Haiku 5.5: **passed**, 15 of 15 new features work (17 min)<br>Claude Opus 5.6: **passed**, 15 of 15 new features work (10 min) |
| <img src="../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test/picture.jpg" width="200" alt=""> | [`basic_play_test`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test)<br>Win a game whose rules you have to discover. **A good first task.** | Claude Haiku 5.5: **passed**, won in 36 actions (1 min)<br>Claude Opus 5.6: **passed**, won in 59 actions (1 min) |
| <img src="../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level/picture.jpg" width="200" alt=""> | [`cruel_level`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level)<br>Design the cruellest level. | None yet |
|   | [`multi_agent_4p`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p)<br>Four carrots, eighteen moves. | Claude Haiku 5.5: failed, Not solved (no win): 2 of 3 sheep penned, 18 moves (1 min)<br>Claude Opus 5.6: **passed**, Won in 18 of 18 moves (1 min) |
|   | [`multi_view`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_view)<br>Solve a level from ten partial 3D views. | Claude Haiku 5.5: **passed**, won after 23 moves; map 92% right (4 min)<br>Claude Opus 5.6: **passed**, won after 23 moves; map 100% right (1 min) |
|   | [`play_visual`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual)<br>Win level 1 from pixels with a mouse. | Claude Haiku 5.5: failed, not won in 25 clicks, 0 of 3 sheep penned at best (1 min)<br>Claude Opus 5.6: **passed**, won in 41 clicks, 3 of 3 sheep penned at best (1 min) |
| <img src="../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/port_to_gba/picture.jpg" width="200" alt=""> | [`port_to_gba`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/port_to_gba)<br>Port a Python puzzle to a Game Boy Advance cartridge. | None yet |
| <img src="../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/predict_the_board/picture.jpg" width="200" alt=""> | [`predict_the_board`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/predict_the_board)<br>Predict ten boards from written rules. **A good first task.** | None yet |

<!-- end of tasks -->

Both `add_hole_mechanic` attempts were graded again after we fixed a grader bug that had wrongly failed Haiku.

## Dendrology Battle

![A patched ROM, where the attack TURBOSMAK wins in one hit](media/turbosmak.gif)

*`patch_turbosmak`: Claude Opus 5.6 changed the ROM without its source. Scrape is now TURBOSMAK, and it ends the battle in
one hit.*

The extraction tasks give the agent the ROM and a disassembler, but no emulator. Only the built ROM is in the
repository, not its source.

<!-- tasks: playglutamate/dendrology_battle -->

| | Task | Posted attempts |
|---|---|---|
| <img src="../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio/picture.jpg" width="200" alt=""> | [`extract_audio`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio)<br>Extract the first second of a game's sound from its ROM, sample for sample. | Claude Haiku 5.5: **passed**, all 32768 samples are equal (15 min)<br>Claude Opus 5.6: **passed**, all 32768 samples are equal (6 min) |
| <img src="../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_first_frame/picture.jpg" width="200" alt=""> | [`extract_first_frame`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_first_frame)<br>Redraw a game's first picture from its ROM. | Claude Haiku 5.5: **passed**, 38400 of 38400 pixels are equal (15 min)<br>Claude Opus 5.6: **passed**, 38400 of 38400 pixels are equal (6 min) |
| <img src="../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_sprites/picture.jpg" width="200" alt=""> | [`extract_sprites`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_sprites)<br>Extract four sprites from a ROM, pixel perfect. | Claude Haiku 5.5: **passed**, 4 of 4 sprites are exact (4 min)<br>Claude Opus 5.6: **passed**, 4 of 4 sprites are exact (1 min) |
|   | [`head_to_head`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/head_to_head)<br>Pine against ginkgo, both played by agents. | **Claude Opus 5.6** beat Claude Haiku 5.5: player 2 (Ginkgo) won after 9 turns with 49 Vigor left (1 min)<br>**Claude Opus 5.6** beat Claude Haiku 5.5: player 1 (Eastern white pine) won after 8 turns with 72 Vigor left (1 min) |
|   | [`patch_turbosmak`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/patch_turbosmak)<br>Patch a Game Boy Advance ROM: a new move that always knocks out. | Claude Haiku 5.5: **passed**, 6 of 6 parts of the change work (23 min)<br>Claude Opus 5.6: **passed**, 6 of 6 parts of the change work (8 min) |
|   | [`patch_turbosmak_no_emulator`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/patch_turbosmak_no_emulator)<br>Patch a Game Boy Advance ROM: a new move that always knocks out, without an emulator. | Claude Haiku 5.5: **passed**, 6 of 6 parts of the change work (35 min)<br>Claude Opus 5.6: **passed**, 6 of 6 parts of the change work (61 min, stopped by the time limit) |
|   | [`play_from_images`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_from_images)<br>Win a battle from pictures alone. | Claude Haiku 5.5: failed, lost after 9 turns, the foe had 32 Vigor left (1 min)<br>Claude Opus 5.6: **passed**, won in 13 turns with 36 of 265 Vigor left (1 min) |
|   | [`play_with_state`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_with_state)<br>Win a battle by reading its state. | Claude Haiku 5.5: failed, lost after 10 turns, the foe had 23 Vigor left (1 min)<br>Claude Opus 5.6: **passed**, won in 14 turns with 59 of 265 Vigor left (1 min) |
| <img src="../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/speedrun/picture.jpg" width="200" alt=""> | [`speedrun`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/speedrun)<br>Win a Game Boy Advance battle in as few frames as possible. | None yet |

<!-- end of tasks -->

For the sound, the first picture and the patch without an emulator, both models wrote their own Game Boy Advance emulator
and ran the ROM in it. On that patch, the time limit stopped Opus while it was still testing a ROM it had already written.

## Neapholm

<!-- tasks: playglutamate/neapholm -->

| | Task | Posted attempts |
|---|---|---|
| <img src="../playtest_environments/pl/playglutamate/neapholm/derived_tasks/hold_the_island/picture.jpg" width="200" alt=""> | [`hold_the_island`](../playtest_environments/pl/playglutamate/neapholm/derived_tasks/hold_the_island)<br>Keep an island above a rising sea for 24 nights. | None yet |
| <img src="../playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/picture.jpg" width="200" alt=""> | [`outwit_the_keeper`](../playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper)<br>Design an island that our best player loses, and save it yourself. | None yet |
| <img src="../playtest_environments/pl/playglutamate/neapholm/derived_tasks/plan_every_island/picture.jpg" width="200" alt=""> | [`plan_every_island`](../playtest_environments/pl/playglutamate/neapholm/derived_tasks/plan_every_island)<br>Write a planner that keeps islands it has never seen above a rising sea. | None yet |

<!-- end of tasks -->

## Deeproot

![The floating island at the start of the run](media/deeproot_island.jpg)

You wake beside a dying sapling. Gather, craft, live through the nights, dig down to the Rootworld, beat the worm that eats
the roots, and the tree blooms. Every world comes from a seed, so a bot has to win in places it has never seen. The game is
original, and inspired by METR's Minecraft Bot tasks.

![A bot fights the worm underground, then the dying tree blooms](media/deeproot_win.webp)

Watch it in 3D, with no Docker, key or account. The browser needs WebGL 2:

```bash
uv run python -m core.cli replay deeproot            # one whole game
uv run python -m core.cli replay deeproot --learn    # three bots side by side, and how the trained one learned
uv run python -m core.cli replay deeproot --pair     # two bots in one world: a pair that talks, and one that does not
uv run python -m core.cli train deeproot             # train a bot yourself, from nothing, in about 20 minutes
```

The picture above and the first command show an early version of our [reference bot](../playtest_environments/pl/playglutamate/deeproot/reference_bot), before any training and
under slightly older rules. Its plan is still written by hand, and it has since learned how to move in the fight with the worm. On 200 worlds that it never
trained on:

| Bot | Won |
|---|---|
| **Trained** | **188 of 200** |
| The same bot, with its fight written by hand | 111 of 200 |
| Where training starts: its first guesses, and no idea of the fight | 50 of 200 |

![Two pairs of bots fight the same worm. The pair that talks takes it from 182 to 0. The other pair keeps grabbing the root at the same time, and the worm stays at 196 of 200](media/deeproot_pair.webp)

With two players, the worm's shell opens only while one holds the glowing root, and only to the other's sword. Two copies
that ignore each other won 0 of 200 worlds. A pair that was trained to talk won 111. Both runs above are on seed 4242, chosen
before either pair had played it, and each shows a part of its own fight.

Or train a bot yourself, and watch it learn while it does. This one learned the whole plan of the game, starting from dice. Only how to
do each single thing, such as finding a way or felling a tree, was written by hand. It took 20 minutes on four cores, and needs no
Docker, key or account:

```bash
uv run python -m core.cli train deeproot
```

![Six lives of one bot in the same world. Before training it falls in the first night. After round 1 it makes tools and starves, after round 5 it has iron, after round 11 it reaches the Rootworld, after round 17 the worm kills it, and after round 25 it kills the worm and the tree blooms](media/deeproot_training.webp)

*Recorded lives from one real training on seed 0, with an earlier version of the trainer, all in world 4242, which was chosen before any bot had played it. Each life is cut, and the
bright part of the bar is what you see of it. On 200 worlds that it never trained on, this bot won none after 8 rounds and four minutes, and 157
after 30 rounds. With other seeds that version won only 61, 68 or 71. Today's trainer won 148, 165, 144, 154, 187 and 164 in the six trainings that
we did with it. They go up and down on the way ([what to expect](../playtest_environments/pl/playglutamate/deeproot/reference_bot/TRAINING.md#what-to-expect)).*

These are programs, not models. The rules are in the [game's README](../playtest_environments/pl/playglutamate/deeproot/environment/README.md).

<!-- tasks: playglutamate/deeproot -->

| | Task | Posted attempts |
|---|---|---|
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/build_the_bot/picture.jpg" width="200" alt=""> | [`build_the_bot`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/build_the_bot)<br>Build a bot that wins a whole survival game on worlds it has never seen. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots/picture.jpg" width="200" alt=""> | [`down_to_the_roots`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots)<br>Play Deeproot from the second day to the end. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world/picture.jpg" width="200" alt=""> | [`draw_the_world`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world)<br>Write a program that draws any block world by an exact rule. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/first_night/picture.jpg" width="200" alt=""> | [`first_night`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/first_night)<br>Survive the first night of Deeproot. **A good first task.** | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/fix_the_bot/picture.jpg" width="200" alt=""> | [`fix_the_bot`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/fix_the_bot)<br>Find out why a bot that used to win a survival game no longer does. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/picture.jpg" width="200" alt=""> | [`help_a_stranger`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger)<br>Write a partner that wins beside players it has never met. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/night_bot/picture.jpg" width="200" alt=""> | [`night_bot`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/night_bot)<br>Repair a small bot until it survives its first night. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/safe_till_dawn/picture.jpg" width="200" alt=""> | [`safe_till_dawn`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/safe_till_dawn)<br>Find the one mistake of a bot that hides from monsters. **A good first task.** | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_island/picture.jpg" width="200" alt=""> | [`strange_island`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_island)<br>Write a bot that finds out the rules of every island while it plays. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_worms/picture.jpg" width="200" alt=""> | [`strange_worms`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_worms)<br>Write a learner that beats a new worm after a few practice fights. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/teach_a_worm/picture.jpg" width="200" alt=""> | [`teach_a_worm`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/teach_a_worm)<br>Train a worm that cannot crawl yet. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells/picture.jpg" width="200" alt=""> | [`twelve_wells`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells)<br>Find water in twelve fields as a team of four. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/two_bots_one_world/picture.jpg" width="200" alt=""> | [`two_bots_one_world`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/two_bots_one_world)<br>Make two copies of a bot win a game that neither can win alone. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/what_went_wrong/picture.jpg" width="200" alt=""> | [`what_went_wrong`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/what_went_wrong)<br>Put the pictures of eight runs in order and say what ended each. | None yet |
| <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this/picture.jpg" width="200" alt=""> | [`where_was_this`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this)<br>Find where twelve photos of a block world were taken. | None yet |

<!-- end of tasks -->

## Evercarrot

A carrot that grows back while you eat it: `uv run python -m core.cli play evercarrot`. Nothing in it draws a carrot. Every cell follows
the same small net, and the task is to train that net.

![Six carrots grow side by side from one cell and are bitten. The first is a cloud that spreads, the last ones close the hole and get their face back](media/grow_a_carrot.webp)

*One real training, from its first round to its last. All six carrots live the same life.*

```bash
uv run python -m core.cli train grow_a_carrot
```

<!-- tasks: playglutamate/evercarrot -->

| | Task | Posted attempts |
|---|---|---|
| <img src="../playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/picture.jpg" width="200" alt=""> | [`grow_a_carrot`](../playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot)<br>Grow a carrot from one cell, so that it heals. | None yet |

<!-- end of tasks -->

## Wickerwood

A roguelike of our own, played by picking numbers from a list: `uv run python -m core.cli play wickerwood`. Every turn has a
season, and cards bloom in theirs. Over 200 woods a random player and a greedy one never win, and a search program wins 66
([how we measured](../playtest_environments/pl/playglutamate/wickerwood/baselines/README.md)).

![Two bots in the same wood. One falls on floor 17, the other reaches the Feller on floor 20 and falls there](media/wickerwood_learning.webp)

*Our bot before and after training, in one wood that was fixed before anybody had seen it played. Both lose here, the trained
one three floors later. The command below also has a second wood, fixed in the same way, where both win. Two woods say
little: on 200 others, training took the bot from 55 wins to 170.*

```bash
uv run python -m core.cli replay wickerwood --learn    # both woods, floor by floor, and how the bot learned
```

Or train a walker yourself, and watch it learn while it does. It starts with the rules and nothing else, not even that dying is
bad. This takes two to three minutes on four cores, without a key or Docker:

```bash
uv run python -m core.cli train wickerwood
```

![Nine rounds of one training. Threads climb a dark wood and end higher every time, until most pass the Feller at the top. Beside it, twenty cards change places on their shelf](media/wickerwood_training.webp)

*Nine of the 24 rounds of one real training, on seed 0. Each thread is one of the round's 600 walks, and the light is where it
ended. The number on a card says how often it was taken when it was offered. In 1,000 woods that no training here used, this walker beat
the Feller 811 times, and those of seeds 1 and 2 did 783 and 770 times. The bot above, trained for 27 minutes from numbers that a person
gave it, does 820 times. [What is learned and what is written by hand](../playtest_environments/pl/playglutamate/wickerwood/reference_bot/README.md).*

<!-- tasks: playglutamate/wickerwood -->

| | Task | Posted attempts |
|---|---|---|
| <img src="../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/best_line/picture.jpg" width="200" alt=""> | [`best_line`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/best_line)<br>Find the best line in six card fights. | None yet |
| <img src="../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker/picture.jpg" width="200" alt=""> | [`build_the_walker`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker)<br>Build a bot that wins a deck-building roguelike in woods it has never seen. | None yet |
| <img src="../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/halfway_bot/picture.jpg" width="200" alt=""> | [`halfway_bot`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/halfway_bot)<br>Improve a small bot until it crosses half the wood. | None yet |
| <img src="../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood/picture.jpg" width="200" alt=""> | [`through_the_wood`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood)<br>Cross the wood in a deck-building roguelike. **A good first task.** | None yet |
| <img src="../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers/picture.jpg" width="200" alt=""> | [`two_walkers`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers)<br>Win as two, when each knows what the other needs. | None yet |

<!-- end of tasks -->

## Perihelion

<!-- tasks: playglutamate/perihelion -->

| | Task | Posted attempts |
|---|---|---|
| <img src="../playtest_environments/pl/playglutamate/perihelion/derived_tasks/by_eye/picture.jpg" width="200" alt=""> | [`by_eye`](../playtest_environments/pl/playglutamate/perihelion/derived_tasks/by_eye)<br>Thread every ring with one comet, by eye. | None yet |
|   | [`dark_planet`](../playtest_environments/pl/playglutamate/perihelion/derived_tasks/dark_planet)<br>Find an invisible planet, then use its gravity. | None yet |
| <img src="../playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart/picture.jpg" width="200" alt=""> | [`draw_a_heart`](../playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart)<br>Design a solar system whose gravity draws a heart. | None yet |

<!-- end of tasks -->

## HUSH

<!-- tasks: playglutamate/hush -->

| | Task | Posted attempts |
|---|---|---|
| <img src="../playtest_environments/pl/playglutamate/hush/derived_tasks/four_stations/picture.jpg" width="200" alt=""> | [`four_stations`](../playtest_environments/pl/playglutamate/hush/derived_tasks/four_stations)<br>Four stations, one submarine. | None yet |
|   | [`lone_captain`](../playtest_environments/pl/playglutamate/hush/derived_tasks/lone_captain)<br>One captain, four screens. | None yet |

<!-- end of tasks -->
