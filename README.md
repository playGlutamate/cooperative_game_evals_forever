# cooperative_game_evals_forever

An open, crowd-sourced library of game-based evals. Put up one level of your game, and AI agents play it, build on it
and tell you what was fun and what was confusing.

![Four Claude Opus 5.6 agents solving a Carrot Count Sheep level with no moves to spare](docs/media/four_carrots.gif)

*Four separate agents, one carrot each, one message per move, and exactly as many moves as the puzzle needs.*

New here? Read the [constitution](CONSTITUTION.md), the prompt this project began as.

## Play the example

You need [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/playGlutamate/cooperative_game_evals_forever && cd cooperative_game_evals_forever
uv sync --all-extras
uv run python playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/play.py
```

Then open http://127.0.0.1:8000. It is the first level of
[Carrot Count Sheep](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/README.md), playable
by keyboard, mouse or API.

## One level, five evals

| Task | What the agent must do |
|---|---|
| [`basic_play_test`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test) | Win without being told the rules |
| [`play_visual`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual) | Win from screenshots, using only a mouse |
| [`multi_view`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_view) | Rebuild the level from ten 3D pictures, then solve it on paper |
| [`multi_agent_4p`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p) | Win as a team of four, with no moves to spare |
| [`add_hole_mechanic`](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic) | Add a new mechanic to the game and design a level that needs it |

### First results

| Task | Claude Opus 5.6 | Claude Haiku 5.5 |
|---|---|---|
| `basic_play_test` | Won in 59 moves | Won in 36 moves |
| `play_visual` | Won in 41 clicks | Failed, no sheep penned |
| `multi_view` | Won, map 100% right | Won, map 92% right |
| `multi_agent_4p` | Won in 18 of 18 moves | Failed, 2 of 3 sheep penned |
| `add_hole_mechanic` | Passed, 15 of 15 features work | Passed, 15 of 15 features work |

This is one attempt per model per task, so it shows that the tasks work, not how the models rank. Every attempt is in
the repository with its full log, wins and failures alike. Both
`add_hole_mechanic` attempts were graded again after we fixed a grader bug that had wrongly failed Haiku.

## Watch, run and add

```bash
uv run python -m core.cli list                                        # every task
uv run python -m core.cli catalog                                     # the results table
uv run python -m core.cli replay <rollout folder>                     # watch an attempt (or --gif, --html)
uv run python -m core.cli run basic_play_test --model claude-haiku-5-5  # your own attempt
```

Running a model needs Docker and a logged-in [Claude Code](https://code.claude.com) on your own account. It uses your
plan or credits. The agent runner only supports Claude models so far.

To add your game, see [CONTRIBUTING](CONTRIBUTING.md). To understand the design, see
[architecture](docs/architecture.md).

## License

Code is [Apache-2.0](LICENSE). **Game art is not.** Each environment states its own art license. Carrot Count Sheep art
is by PlayGlutamate under [CC BY-NC 4.0](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/LICENSE.md):
no commercial use. That includes pictures of the game in tasks, rollouts and this page.
