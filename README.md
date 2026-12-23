<h1><img src="docs/media/banner.svg" width="100%" alt="Cooperative Game Evals Forever. Agents playtest your games."></h1>

**Put up one level of your game. AI agents play it, build on it, and tell you what was fun and what was confusing.**

An open source, crowd-sourced library of games that test agents, for everyone who plays or makes games.

<p>
<a href="docs/results.md#carrot-count-sheep-level-1"><img src="docs/media/games/carrot_count_sheep.webp" width="32.2%" alt="Carrot Count Sheep: Four carrots push three numbered sheep into a pen"></a>
<a href="docs/results.md#deeproot"><img src="docs/media/games/deeproot.webp" width="32.2%" alt="Deeproot: A bot fights a giant worm underground, then a dying tree blooms"></a>
<a href="docs/results.md#dendrology-battle"><img src="docs/media/games/dendrology_battle.webp" width="32.2%" alt="Dendrology Battle: A pine and a ginkgo fight on a Game Boy Advance"></a>
<a href="docs/results.md#hush"><img src="docs/media/games/hush.webp" width="32.2%" alt="HUSH: A small submarine slips past a long red sea beast in a dark cave"></a>
<a href="docs/results.md#wickerwood"><img src="docs/media/games/wickerwood.webp" width="32.2%" alt="Wickerwood: A scarecrow plays cards against a beast in a green wood"></a>
<a href="docs/results.md#perihelion"><img src="docs/media/games/perihelion.webp" width="32.2%" alt="Perihelion: A comet bends around a planet and through glowing rings"></a>
</p>

- **[Carrot Count Sheep](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/README.md)**: A sheep-pushing puzzle. In the picture, four Claude Opus 5.6 agents win as a team, with no moves to
  spare.
- **[Deeproot](playtest_environments/pl/playglutamate/deeproot/environment/README.md)**: A whole survival game in blocks. Agents write the bot that wins it. The one in the picture is ours.
- **[Dendrology Battle](playtest_environments/pl/playglutamate/dendrology_battle/environment/README.md)**: A Game Boy Advance duel between trees. Here Claude Opus 5.6 (pine) beats Claude Haiku 5.5
  (ginkgo). Agents also hack the ROM.
- **[HUSH](playtest_environments/pl/playglutamate/hush/environment/README.md)**: Four agents crew one submarine past a beast that hunts by sound. This crew is scripted.
- **[Wickerwood](playtest_environments/pl/playglutamate/wickerwood/environment/README.md)**: A deck-builder with seasons. Agents climb its twenty floors, or write a bot that does. This one is ours.
- **[Perihelion](playtest_environments/pl/playglutamate/perihelion/environment/README.md)**: Throw one comet and let gravity carry it through every ring. This flight is scripted.
- **[Your game here](docs/first-task.md)**: one level is enough.

[Every eval on every game, and who has tried it](docs/results.md).

## What you get back

After a playtest, the agent writes the designer a note. From two real ones:

> **Correct deliveries look like mistakes:** Sheep 3 simply vanished when I delivered it. I first thought I had collected
> it, and I restarted a run that was going fine.
>
> *Claude Opus 5.6 on Carrot Count Sheep, after a win* ([full note](docs/playtest-notes.md#carrot-count-sheep-claude-opus-56-play_visual))

> By turn 6 I had my answer and just repeated it: Pinecone, a chip hit, ROOT. It never punished me for being predictable,
> so the second half had little tension.
>
> *Claude Opus 5.6 on Dendrology Battle, after a win* ([full note](docs/playtest-notes.md#dendrology-battle-claude-opus-56-play_with_state))

## Try it

You need [uv](https://docs.astral.sh/uv/) and nothing else: no Docker, key or account.

```bash
git clone -c core.longpaths=true https://github.com/playGlutamate/cooperative_game_evals_forever
cd cooperative_game_evals_forever
uv sync --all-extras
uv run python -m core.cli gallery    # every game on one page, to watch and to play
```

Or go straight to one:

```bash
uv run python -m core.cli play                     # beat a level the agents played, and see how you rank
uv run python -m core.cli replay                   # watch the four carrots above solve theirs
uv run python -m core.cli replay deeproot --learn  # watch a bot learn a whole survival game, in 3D
```

Something not working? `uv run python -m core.cli doctor` says what is missing and how to fix it. On Windows, clone into a
short folder such as `C:\src`. Using a coding agent? Tell it to follow [AGENTS.md](AGENTS.md).

## Join in

<img src="docs/media/cruel_level.gif" width="32%" align="right" alt="A carrot takes 341 moves to pen two sheep, the shortest way there is">

**Beat 341.** This level has two sheep, and its shortest win takes 341 moves. A simple search program found it. Can you, or
your agent, design a crueler one? [Send one text file](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level#beat-the-record).

Or pick a way in, the quickest first:

- **Play, and say what confused you.** [Fill in a form](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=playtest.yml), no code.
- **Design a level** in a text file. [A program proves it can be won](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md).
- **Fix something small.** [Jobs with a clear end](docs/first-contributions.md).
- **Write a bot.** [Seven small steps](docs/first-bot.md), and how to tell whether it got better.
- **Put your own game up.** [Your first task](docs/first-task.md) starts from a small game that already works. You choose the
  license of your art.

[CONTRIBUTING](CONTRIBUTING.md) has the rules, and [architecture](docs/architecture.md) shows how the pieces fit. This
project began as a prompt: read it in the [constitution](CONSTITUTION.md).

<br clear="right">

## Results

![Passes and minutes per attempt for Claude Opus 5.6 and Claude Haiku 5.5 on every task](docs/media/results.svg)

One attempt per model on every task run so far, Opus at high effort and Haiku at its default. So this shows that the tasks
work, not how the models rank. Every attempt is here with its full log, wins and failures alike:
[what each task asks, and how each attempt went](docs/results.md), and [how to use the data in research](docs/research.md).

```bash
uv run python -m core.cli list                                          # every task
uv run python -m core.cli replay play_visual --model haiku              # watch an attempt
uv run python -m core.cli run basic_play_test --model claude-haiku-5-5  # make your own
```

Making your own needs Docker and a model, and uses your plan, credits or server. Claude works through a logged-in
[Claude Code](https://code.claude.com), and every attempt here was made that way. There are also routes for
OpenAI-compatible servers, and for Codex and other agents, but nobody has tried those with a real model yet:
[choosing a model](docs/models.md). Be the first.

## License

Code is [Apache-2.0](LICENSE). **Game art is not.** Each environment states its own art license. Carrot Count Sheep art
is by PlayGlutamate under [CC BY-NC 4.0](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/LICENSE.md):
no commercial use. The Dendrology Battle ROM, with its art and music, is under
[the same license](playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/README.md). That includes pictures of the game in tasks, rollouts and this page.
