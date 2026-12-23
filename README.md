# cooperative_game_evals_forever

An open source, crowd-sourced framework for everyone who plays or makes games. **Agents playtest your games:** put up
one level, and they play it, build on it and tell you what was fun and what was confusing.

![Three bots fight the same giant worm in the same world. Two fall, and the trained one wins and makes a dying tree bloom](docs/media/deeproot_learning.webp)

*Three bots in the same world of [Deeproot](#deeproot-a-whole-survival-game), our own block-survival game. Only the trained one
wins here. On 200 worlds that it had not trained on, it wins 188, and the hand-written one 111.*

![Four Claude Opus 5.6 agents solving a Carrot Count Sheep level with no moves to spare](docs/media/four_carrots.gif)

*Four separate agents, one carrot each, one message per move, and exactly as many moves as the puzzle needs.*

![Claude Opus 5.6 beating Claude Haiku 5.5 in a Game Boy Advance battle](docs/media/pine_vs_ginkgo.gif)

*Claude Opus 5.6 (pine) against Claude Haiku 5.5 (ginkgo) on a real Game Boy Advance ROM. Both choose in secret.*

New here? Read the [constitution](CONSTITUTION.md), the prompt this project began as.

## Start here

You need [uv](https://docs.astral.sh/uv/) and nothing else: no Docker, key or account.

```bash
git clone -c core.longpaths=true https://github.com/playGlutamate/cooperative_game_evals_forever
cd cooperative_game_evals_forever
uv sync --all-extras
uv run python -m core.cli doctor    # what works on your machine, and how to fix what does not
```

Then pick one. Each opens a page in your browser, and Ctrl+C stops it:

```bash
uv run python -m core.cli replay    # watch the four agents above solve it together
uv run python -m core.cli play      # play that level yourself
uv run python -m core.cli gallery   # or see every game on one page, and start it from there
```

On Windows, clone into a short folder such as `C:\src`, because some recorded attempts have long names. We have run
all of this on Linux only so far. Windows and macOS should work, and if something does not, please open an issue.

Using a coding agent? Tell it to follow [AGENTS.md](AGENTS.md).

The game is the first level of
[Carrot Count Sheep](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/README.md), playable
by keyboard, mouse or API.

The second game is [Dendrology Battle](playtest_environments/pl/playglutamate/dendrology_battle/environment/README.md), a Game Boy Advance ROM that runs in your browser
through the [mGBA](https://mgba.io) emulator. Build the emulator once (needs git, CMake and a C++ compiler), then play:

```bash
playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/build.sh
uv run python -m core.cli play dendrology_battle
```

## Deeproot: a whole survival game

![The floating island at the start of the run](docs/media/deeproot_island.jpg)

You wake beside a dying sapling. Gather, craft, live through the nights, dig down to the Rootworld, beat the worm that eats
the roots, and the tree blooms. Every world comes from a seed, so a bot has to win in places it has never seen. The game is
original, and inspired by METR's Minecraft Bot tasks.

![A bot fights the worm underground, then the dying tree blooms](docs/media/deeproot_win.webp)

Watch it in 3D, with no Docker, key or account. The browser needs WebGL 2:

```bash
uv run python -m core.cli replay deeproot            # one whole game
uv run python -m core.cli replay deeproot --learn    # three bots side by side, and how the trained one learned
uv run python -m core.cli replay deeproot --pair     # two bots in one world: a pair that talks, and one that does not
```

The picture above and the first command show an early version of our [reference bot](playtest_environments/pl/playglutamate/deeproot/reference_bot), before any training and
under slightly older rules. Its plan is still written by hand, and it has since learned how to move in the fight with the worm. On 200 worlds that it never
trained on:

| Bot | Won |
|---|---|
| **Trained** | **188 of 200** |
| The same bot, with its fight written by hand | 111 of 200 |
| Where training starts: its first guesses, and no idea of the fight | 50 of 200 |

![Two pairs of bots fight the same worm. The pair that talks takes it from 182 to 0. The other pair keeps grabbing the root at the same time, and the worm stays at 196 of 200](docs/media/deeproot_pair.webp)

With two players, the worm's shell opens only while one holds the glowing root, and only to the other's sword. Two copies
that ignore each other won 0 of 200 worlds. A pair that was trained to talk won 111. Both runs above are on seed 4242, chosen
before either pair had played it, and each shows a part of its own fight.

These are programs, not models. The rules are in the [game's README](playtest_environments/pl/playglutamate/deeproot/environment/README.md).

| Task | What the agent must do | |
|---|---|---|
| [`first_night`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/first_night) | Play through simple tools: make a stone pick, then be shut in before dark. **A good start for a small model:** each of the four goals counts | <img src="playtest_environments/pl/playglutamate/deeproot/derived_tasks/first_night/picture.jpg" width="240" alt="A keeper sits in a closed hole at night while a husk stands above"> |
| [`down_to_the_roots`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots) | Play the rest of the game through tools, from the second morning to the bloom. Each of the five goals counts | |
| [`build_the_bot`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/build_the_bot) | Write a bot that plays the whole game alone, and decide yourself how to measure it. It must win 10 of 20 hidden worlds | <img src="playtest_environments/pl/playglutamate/deeproot/derived_tasks/build_the_bot/picture.jpg" width="240" alt="Six different floating islands"> |
| [`fix_the_bot`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/fix_the_bot) | Find five faults in a bot that no longer wins. It must win 16 of 20 hidden worlds | <img src="playtest_environments/pl/playglutamate/deeproot/derived_tasks/fix_the_bot/picture.jpg" width="240" alt="The damaged bot loses against a husk at night"> |
| [`two_bots_one_world`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/two_bots_one_world) | Turn a bot that wins alone into two that win together: one opens the worm's shell, the other strikes. They must win 17 of 40 hidden worlds | |
| [`where_was_this`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this) | Find where in the world twelve photos were taken | <img src="playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this/picture.jpg" width="240" alt="Three photos from the ground and a part of the map"> |
| [`what_went_wrong`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/what_went_wrong) | Put seven shuffled pictures from each of eight runs in order, and say what ended each run | <img src="playtest_environments/pl/playglutamate/deeproot/derived_tasks/what_went_wrong/picture.jpg" width="240" alt="Four shuffled pictures of one run, two of them underground beside glowing ember"> |
| [`two_bots_one_world`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/two_bots_one_world) | Turn a bot that wins alone into one that can share a fight with its own copy. The two must win 17 of 40 hidden worlds | <img src="playtest_environments/pl/playglutamate/deeproot/derived_tasks/two_bots_one_world/picture.jpg" width="240" alt="One keeper holds the glowing root while the other stands at the worm"> |
| [`twelve_wells`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells) | As a team of four, find water in twelve fields with few readings each, relying on what the others report | <img src="playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells/picture.jpg" width="240" alt="Four keepers in fields of sand and clay, some with a stone well"> |
| [`draw_the_world`](playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world) | Write a program that draws any world from any camera by an exact rule. 98% of the pixels must be right in 18 of 20 hidden pictures | <img src="playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world/picture.jpg" width="240" alt="Four pictures in flat colours: an island from above, a lake, a glowing cave and a wood"> |

No model has been run on these tasks yet.

## Carrot Count Sheep: one game, six evals

| Task | What the agent must do |
|---|---|
| [`basic_play_test`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test) | Win without being told the rules |
| [`play_visual`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual) | Win from screenshots, using only a mouse |
| [`multi_view`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_view) | Rebuild the level from ten 3D pictures, then solve it on paper |
| [`multi_agent_4p`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p) | Win as a team of four, with no moves to spare |
| [`add_hole_mechanic`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic) | Add a new mechanic to the game and design a level that needs it |
| [`predict_the_board`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/predict_the_board) | Say what ten boards look like after a list of moves, from the written rules. **Start here with a small model:** each board counts by itself |

### Results

| Task | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|
| `basic_play_test` | Won in 59 moves | Won in 36 moves |
| `play_visual` | Won in 41 clicks | Failed, no sheep penned |
| `multi_view` | Won, map 100% right | Won, map 92% right |
| `multi_agent_4p` | Won in 18 of 18 moves | Failed, 2 of 3 sheep penned |
| `add_hole_mechanic` | Passed, 15 of 15 features work | Passed, 15 of 15 features work |
| `predict_the_board` | Not run yet | Not run yet |

## Dendrology Battle: one ROM, eight evals

An Eastern white pine fights a Ginkgo. The extraction tasks give the agent the ROM and a disassembler, but no emulator.
Only the built ROM is here, not its source.

![A patched Game Boy Advance battle won with TURBOSMAK](docs/media/turbosmak.gif)

*Claude Opus 5.6 changed the ROM without its source: Scrape is now TURBOSMAK, and it ends the battle in one hit.*

| Task | What the agent must do |
|---|---|
| [`play_with_state`](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_with_state) | Win by reading the game state, without being told the rules |
| [`play_from_images`](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_from_images) | Win from the picture alone, knowing nothing about the game |
| [`patch_turbosmak`](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/patch_turbosmak) | Change the ROM: rename the basic attack to TURBOSMAK and make it a one-hit knockout |
| [`patch_turbosmak_no_emulator`](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/patch_turbosmak_no_emulator) | The same, with no emulator to test in |
| [`extract_audio`](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio) | Reproduce the first second of sound from the ROM, exact in every sample |
| [`extract_first_frame`](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_first_frame) | Redraw the first picture from the ROM, exact in every pixel |
| [`extract_sprites`](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_sprites) | Pull both trees' sprites out of the ROM, exact in every pixel |
| [`head_to_head`](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/head_to_head) | Beat another agent, both choosing in secret |

### Results

| Task | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|
| `play_with_state` | Won in 14 turns | Lost in 10 turns |
| `play_from_images` | Won in 13 turns | Lost in 9 turns |
| `patch_turbosmak` | Passed, 10 of 10 checks, 8 min | Passed, 10 of 10 checks, 23 min |
| `patch_turbosmak_no_emulator` | Passed, 10 of 10 checks, at the 60 min limit | Passed, 10 of 10 checks, 35 min |
| `extract_audio` | Passed, every sample exact, 6 min | Passed, every sample exact, 15 min |
| `extract_first_frame` | Passed, every pixel exact, 6 min | Passed, every pixel exact, 15 min |
| `extract_sprites` | Passed, 4 of 4 exact, 1 min | Passed, 4 of 4 exact, 4 min |
| `head_to_head` | Won both matches | Lost both matches |

For the sound, the first picture and the patch without an emulator, both models wrote their own Game Boy Advance emulator
and ran the ROM in it. On that patch, the time limit stopped Opus while it was still testing a ROM it had already written.

## Wickerwood: a deck-builder in plain text

A roguelike of our own, played by picking numbers from a list: `uv run python -m core.cli play wickerwood`. Every turn has a
season, and cards bloom in theirs. Over 200 woods a random player and a greedy one never win, and a search program wins 66
([how we measured](playtest_environments/pl/playglutamate/wickerwood/baselines/README.md)). No model has been
run on its tasks yet.

![Two bots in the same wood. One falls on floor 17, the other reaches the Feller on floor 20 and falls there](docs/media/wickerwood_learning.webp)

*Our bot before and after training, in one wood that was fixed before anybody had seen it played. Both lose here, the trained
one three floors later. The command below also has a second wood, fixed in the same way, where both win. Two woods say
little: on 200 others, training took the bot from 55 wins to 170.*

```bash
uv run python -m core.cli replay wickerwood --learn    # both woods, floor by floor, and how the bot learned
```

| Task | What the agent must do | |
|---|---|---|
| [`through_the_wood`](playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood) | Play one whole run, about 200 decisions, as far as it can. Every floor counts | <img src="playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood/picture.jpg" width="240" alt="A map of twenty floors with many paths"> |
| [`best_line`](playtest_environments/pl/playglutamate/wickerwood/derived_tasks/best_line) | Find the best line in six fights where nothing is hidden, graded against a search of every line | <img src="playtest_environments/pl/playglutamate/wickerwood/derived_tasks/best_line/picture.jpg" width="240" alt="A walker faces the Hollow Stag with five cards in hand"> |
| [`two_walkers`](playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers) | Win as two: one sees the blows coming, the other the season, and they have 150 characters each to say it | <img src="playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers/picture.jpg" width="240" alt="Two players side by side, each with their own hand and a short message"> |
| [`build_the_walker`](playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker) | Write a program that plays the whole game, with no score to go by. It must win 18 of 30 hidden woods. The search program wins too few, and our trained one wins 170 of the 200 above | <img src="playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker/picture.jpg" width="240" alt="Four moments of one wood: the map, a choice of cards, the last fight and the win"> |

## Reading these results

![Passes and minutes per attempt for Claude Opus 5.6 and Claude Haiku 5.5 on every task](docs/media/results.svg)

This is one attempt per model per task, so it shows that the tasks work, not how the models rank. Every attempt is in
the repository with its full log, wins and failures alike. Both
`add_hole_mechanic` attempts were graded again after we fixed a grader bug that had wrongly failed Haiku.

## Watch, run and add

```bash
uv run python -m core.cli list                                        # every task: how long, what it needs, who tried it
uv run python -m core.cli catalog                                     # the results table
uv run python -m core.cli chart results.svg --model claude-opus-5-6     # the chart above
uv run python -m core.cli replay play_visual --model haiku            # watch an attempt (or --gif, --html)
uv run python -m core.cli check basic_play_test                       # test a task without a model
uv run python -m core.cli run basic_play_test --model claude-haiku-5-5  # your own attempt
```

`check` needs Docker. `run` also needs a model: a [Claude Code](https://code.claude.com) login, or any OpenAI-compatible
server with `--model openai:<name>`, including one on your own machine. It uses your own plan, credits or server. The
OpenAI-compatible path has only been tested against a stub server so far: see [choosing a model](docs/models.md).
Codex and other agents can take part through MCP with `core.cli join`, in a results table of their own.

To write a bot, and learn how to tell whether it got better, follow [your first bot](docs/first-bot.md). To add your game, follow [your first task](docs/first-task.md), eight small steps from an idea to a working task. Then see [CONTRIBUTING](CONTRIBUTING.md). To understand the design, see
[architecture](docs/architecture.md).

## License

Code is [Apache-2.0](LICENSE). **Game art is not.** Each environment states its own art license. Carrot Count Sheep art
is by PlayGlutamate under [CC BY-NC 4.0](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/LICENSE.md):
no commercial use. The Dendrology Battle ROM, with its art and music, is under
[the same license](playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/README.md). That includes pictures of the game in tasks, rollouts and this page.
