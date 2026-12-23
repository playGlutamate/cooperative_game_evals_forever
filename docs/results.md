# Results

One attempt per model on every task run so far, Claude Opus 5.6 at high effort and Claude Haiku 5.5 at its default. That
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

## Carrot Count Sheep, level 1

![Claude Opus 5.6 wins from screenshots, with only a mouse](media/mouse_only.gif)

*`play_visual`: Claude Opus 5.6 wins from screenshots, with only a mouse.*

| Task | What the agent must do | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|---|
| [`basic_play_test`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test) | Win without being told the rules | Won in 59 moves | Won in 36 moves |
| [`play_visual`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual) | Win from screenshots, using only a mouse | Won in 41 clicks | Failed, no sheep penned |
| [`multi_view`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_view) | Rebuild the level from ten 3D pictures, then solve it on paper | Won, map 100% right | Won, map 92% right |
| [`multi_agent_4p`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p) | Win as a team of four, with no moves to spare | Won in 18 of 18 moves | Failed, 2 of 3 sheep penned |
| [`add_hole_mechanic`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic) | Add a new mechanic to the game and design a level that needs it | Passed, 15 of 15 features work | Passed, 15 of 15 features work |
| [`cruel_level`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level) | Design a level whose shortest win is as long as possible. 300 moves pass | Not run yet | Not run yet |
| [`predict_the_board`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/predict_the_board) | Say what ten boards look like after a list of moves, from the written rules. **Start here with a small model:** each board counts by itself | Not run yet | Not run yet |
| [`port_to_gba`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/port_to_gba) | Turn the Python game into a Game Boy Advance cartridge that plays the same, on levels it has not seen | Not run yet | Not run yet |

Both `add_hole_mechanic` attempts were graded again after we fixed a grader bug that had wrongly failed Haiku.

## Dendrology Battle

![A patched ROM, where the attack TURBOSMAK wins in one hit](media/turbosmak.gif)

*`patch_turbosmak`: Claude Opus 5.6 changed the ROM without its source. Scrape is now TURBOSMAK, and it ends the battle in
one hit.*

The extraction tasks give the agent the ROM and a disassembler, but no emulator. Only the built ROM is in the
repository, not its source.

| Task | What the agent must do | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|---|
| [`play_with_state`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_with_state) | Win by reading the game state, without being told the rules | Won in 14 turns | Lost in 10 turns |
| [`play_from_images`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_from_images) | Win from the picture alone, knowing nothing about the game | Won in 13 turns | Lost in 9 turns |
| [`patch_turbosmak`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/patch_turbosmak) | Change the ROM: rename the basic attack to TURBOSMAK and make it a one-hit knockout | Passed, 10 of 10 checks, 8 min | Passed, 10 of 10 checks, 23 min |
| [`patch_turbosmak_no_emulator`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/patch_turbosmak_no_emulator) | The same, with no emulator to test in | Passed, 10 of 10 checks, at the 60 min limit | Passed, 10 of 10 checks, 35 min |
| [`extract_audio`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio) | Reproduce the first second of sound from the ROM, exact in every sample | Passed, every sample exact, 6 min | Passed, every sample exact, 15 min |
| [`extract_first_frame`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_first_frame) | Redraw the first picture from the ROM, exact in every pixel | Passed, every pixel exact, 6 min | Passed, every pixel exact, 15 min |
| [`extract_sprites`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_sprites) | Pull both trees' sprites out of the ROM, exact in every pixel | Passed, 4 of 4 exact, 1 min | Passed, 4 of 4 exact, 4 min |
| [`head_to_head`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/head_to_head) | Beat another agent, both choosing in secret | Won both matches | Lost both matches |
| [`speedrun`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/speedrun) | Win in as few frames as possible, choosing the buttons of every frame. 1300 frames pass | Not run yet | Not run yet |

For the sound, the first picture and the patch without an emulator, both models wrote their own Game Boy Advance emulator
and ran the ROM in it. On that patch, the time limit stopped Opus while it was still testing a ROM it had already written.

## Neapholm

| Task | What the agent must do | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|---|
| [`hold_the_island`](../playtest_environments/pl/playglutamate/neapholm/derived_tasks/hold_the_island) | Plan 24 days of farming and dyke building against a known tide table, and keep 12 people | Not run yet | Not run yet |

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
uv run python -m core.cli train deeproot             # train the bot yourself, from the start, in a few minutes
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

Or train the bot yourself, and watch it learn while it does. This took three and a half minutes on four cores, and needs no Docker, key or
account:

```bash
uv run python -m core.cli train deeproot
```

![Eight rounds of training. 48 small keepers, one for each version of the bot, fight the worm in every round, and in the last one they win most of their fights. Beside them, the same world before training, where the keeper falls, and now, where the tree blooms](media/deeproot_training.webp)

*One real training, sped up, on seed 0. On 200 worlds that it never trained on, this bot won 50 before and 169 after.*

These are programs, not models. The rules are in the [game's README](../playtest_environments/pl/playglutamate/deeproot/environment/README.md).

| Task | What the agent must do | |
|---|---|---|
| [`first_night`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/first_night) | Play through simple tools: make a stone pick, then be shut in before dark. **A good start for a small model:** each of the four goals counts | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/first_night/picture.jpg" width="240" alt="A keeper sits in a closed hole at night while a husk stands above"> |
| [`down_to_the_roots`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots) | Play the rest of the game through tools, from the second morning to the bloom. Each of the five goals counts | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots/picture.jpg" width="240" alt="A keeper in iron armour strikes the stunned worm"> |
| [`build_the_bot`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/build_the_bot) | Write a bot that plays the whole game alone, and decide yourself how to measure it. It must win 30 of 40 hidden worlds | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/build_the_bot/picture.jpg" width="240" alt="Six different floating islands"> |
| [`fix_the_bot`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/fix_the_bot) | Find five faults in a bot that no longer wins. It must win 32 of 40 hidden worlds | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/fix_the_bot/picture.jpg" width="240" alt="The damaged bot loses against a husk at night"> |
| [`strange_worms`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_worms) | Write a program that gets to know a new worm in 300 steps of practice, then beats it. It must win 64% of its fights with 240 hidden worms | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_worms/picture.jpg" width="240" alt="Four fights with four different worms in caves"> |
| [`two_bots_one_world`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/two_bots_one_world) | Turn a bot that wins alone into two that win together: one opens the worm's shell, the other strikes. They must win 17 of 40 hidden worlds | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/two_bots_one_world/picture.jpg" width="240" alt="One keeper holds the glowing root while the other stands at the worm"> |
| [`where_was_this`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this) | Find where in the world twelve photos were taken | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this/picture.jpg" width="240" alt="Three photos from the ground and a part of the map"> |
| [`what_went_wrong`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/what_went_wrong) | Put seven shuffled pictures from each of eight runs in order, and say what ended each run | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/what_went_wrong/picture.jpg" width="240" alt="Four shuffled pictures of one run, two of them underground beside glowing ember"> |
| [`twelve_wells`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells) | As a team of four, find water in twelve fields with few readings each, relying on what the others report | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells/picture.jpg" width="240" alt="Four keepers in fields of sand and clay, some with a stone well"> |
| [`draw_the_world`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world) | Write a program that draws any world from any camera by an exact rule. 98% of the pixels must be right in 18 of 20 hidden pictures | <img src="../playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world/picture.jpg" width="240" alt="Four pictures in flat colours: an island from above, a lake, a glowing cave and a wood"> |

No model has been run on these tasks yet.

## Wickerwood

A roguelike of our own, played by picking numbers from a list: `uv run python -m core.cli play wickerwood`. Every turn has a
season, and cards bloom in theirs. Over 200 woods a random player and a greedy one never win, and a search program wins 66
([how we measured](../playtest_environments/pl/playglutamate/wickerwood/baselines/README.md)). No model has been
run on its tasks yet.

![Two bots in the same wood. One falls on floor 17, the other reaches the Feller on floor 20 and falls there](media/wickerwood_learning.webp)

*Our bot before and after training, in one wood that was fixed before anybody had seen it played. Both lose here, the trained
one three floors later. The command below also has a second wood, fixed in the same way, where both win. Two woods say
little: on 200 others, training took the bot from 55 wins to 170.*

```bash
uv run python -m core.cli replay wickerwood --learn    # both woods, floor by floor, and how the bot learned
```

| Task | What the agent must do | |
|---|---|---|
| [`through_the_wood`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood) | Play one whole run, about 200 decisions, as far as it can. Every floor counts | <img src="../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood/picture.jpg" width="240" alt="A map of twenty floors with many paths"> |
| [`best_line`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/best_line) | Find the best line in six fights where nothing is hidden, graded against a search of every line | <img src="../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/best_line/picture.jpg" width="240" alt="A walker faces the Hollow Stag with five cards in hand"> |
| [`two_walkers`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers) | Win as two: one sees the blows coming, the other the season, and they have 150 characters each to say it | <img src="../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers/picture.jpg" width="240" alt="Two players side by side, each with their own hand and a short message"> |
| [`build_the_walker`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker) | Write a program that plays the whole game, with no score to go by. It must win 42 of 60 hidden woods. The search program wins too few, and our trained one wins 170 of the 200 above | <img src="../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker/picture.jpg" width="240" alt="Four moments of one wood: the map, a choice of cards, the last fight and the win"> |

## Perihelion

| Task | What the agent must do | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|---|
| [`by_eye`](../playtest_environments/pl/playglutamate/perihelion/derived_tasks/by_eye) | Thread every ring with one comet, from pictures alone, with 40 launches for three levels | Not run yet | Not run yet |
| [`dark_planet`](../playtest_environments/pl/playglutamate/perihelion/derived_tasks/dark_planet) | Find an invisible planet from recorded flights, then use its gravity | Not run yet | Not run yet |

## HUSH

| Task | What the agent must do | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|---|
| [`four_stations`](../playtest_environments/pl/playglutamate/hush/derived_tasks/four_stations) | Crew a submarine as a team of four, each with a different screen, and get three divers past the beast | Not run yet | Not run yet |
| [`lone_captain`](../playtest_environments/pl/playglutamate/hush/derived_tasks/lone_captain) | The same dive alone, with all four screens | Not run yet | Not run yet |
