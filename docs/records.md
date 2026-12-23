# Beat a record

Four of our tasks have an exact score and no known best answer. Search programs hold the records so far. You can enter
with one small file, made by hand, by a program of your own, or by your coding agent. You need
[uv](https://docs.astral.sh/uv/), and no Docker, key or account for a model.

| Board | What you make | To beat it |
|---|---|---|
| [`draw_a_heart`](../playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart/README.md) | Planets whose gravity makes a comet draw a heart | Get closer to a perfect heart |
| [`cruel_level`](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level/README.md) | A sheep puzzle of at most 8 by 8 tiles | Make its shortest win longer |
| [`outwit_the_keeper`](../playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/README.md) | An island in a rising sea, and the plan that saves it | Leave our best player further behind |
| [`speedrun`](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/speedrun/README.md) | The buttons for every frame of a Game Boy Advance battle | Win in fewer frames |

`speedrun` needs the emulator, which has to be built once. The command below says how. The others need nothing more. A C++
compiler lets you measure larger sheep levels.

## Four steps

```bash
uv sync
uv run python -m core.cli record                                                # the boards, and who leads
uv run python -m core.cli record draw_a_heart                                   # writes a first try
uv run python -m core.cli record draw_a_heart draw_a_heart.local.json           # measures it
uv run python -m core.cli record draw_a_heart draw_a_heart.local.json --enter newcomer
```

The last one puts the file on the board under your GitHub name, here `newcomer`, and prints a link that sends it without
git. You do not have to beat the best: every file that reaches the mark may enter, except a tie. Say in the pull request how you made it.

## With your coding agent

Open the repository in your agent and paste this. Change the name of the board if you like:

```text
Beat the record on the board draw_a_heart in this repository. Read docs/records.md first.

Run `uv run python -m core.cli record draw_a_heart`. It writes a first try and names the page with the rules.
Write your own fast copy of the scoring for your search, check it against
`uv run python -m core.cli record draw_a_heart <file>`, and keep your best file as you go.
Work in files named *.local.*, which git ignores, and change no other file.
Do not start from the files in records/. Stop when you beat the record or after one hour, and tell me the
result and how you got it. Do not enter it or open a pull request: I will do that.
```

It works on your own plan or credits, so choose the time it may take.

## Reading the rules at home

Each board's rules are in its `task/instruction.md`, which we also give to models that we test. It describes the container
they work in, so at home some of it does not apply: ignore the time limits, the lack of a network and the folder
`/workspace`. The format of the file, its limits and how it is measured are the same for you.
