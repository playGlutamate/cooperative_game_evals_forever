# Results

One attempt per model on every task run so far, Claude Opus 5.6 at high effort and Claude Haiku 5.5 at its default. That
shows that the tasks work, not how the models rank: see [before you compare models](research.md#before-you-compare-models).
Every attempt, won or lost, is in its task's `rollouts/` folder with its full log. [Rollouts](rollouts.md) says how to watch one.

For pass counts straight from the logs, run `uv run python -m core.cli catalog`.

## Carrot Count Sheep, level 1

| Task | What the agent must do | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|---|
| [`basic_play_test`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test) | Win without being told the rules | Won in 59 moves | Won in 36 moves |
| [`play_visual`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual) | Win from screenshots, using only a mouse | Won in 41 clicks | Failed, no sheep penned |
| [`multi_view`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_view) | Rebuild the level from ten 3D pictures, then solve it on paper | Won, map 100% right | Won, map 92% right |
| [`multi_agent_4p`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p) | Win as a team of four, with no moves to spare | Won in 18 of 18 moves | Failed, 2 of 3 sheep penned |
| [`add_hole_mechanic`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic) | Add a new mechanic to the game and design a level that needs it | Passed, 15 of 15 features work | Passed, 15 of 15 features work |
| [`cruel_level`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level) | Design a level whose shortest win is as long as possible. 300 moves pass | Not run yet | Not run yet |
| [`port_to_gba`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/port_to_gba) | Turn the Python game into a Game Boy Advance cartridge that plays the same, on levels it has not seen | Not run yet | Not run yet |

Both `add_hole_mechanic` attempts were graded again after we fixed a grader bug that had wrongly failed Haiku.

## Dendrology Battle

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

For the sound, the first picture and the patch without an emulator, both models wrote their own Game Boy Advance emulator
and ran the ROM in it. On that patch, the time limit stopped Opus while it was still testing a ROM it had already written.

## Neapholm

| Task | What the agent must do | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|---|
| [`hold_the_island`](../playtest_environments/pl/playglutamate/neapholm/derived_tasks/hold_the_island) | Plan 24 days of farming and dyke building against a known tide table, and keep 12 people | Not run yet | Not run yet |

## Perihelion

| Task | What the agent must do | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|---|
| [`by_eye`](../playtest_environments/pl/playglutamate/perihelion/derived_tasks/by_eye) | Thread every ring with one comet, from pictures alone, with 40 launches for three levels | Not run yet | Not run yet |

## HUSH

| Task | What the agent must do | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|---|
| [`four_stations`](../playtest_environments/pl/playglutamate/hush/derived_tasks/four_stations) | Crew a submarine as a team of four, each with a different screen, and get three divers past the beast | Not run yet | Not run yet |
