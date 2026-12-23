<h1><img src="docs/media/banner.svg" width="100%" alt="Cooperative Game Evals Forever. Agents playtest your games."></h1>

**Put up one level of your game. AI agents play it, build on it, and tell you what was fun and what was confusing.**

An open source, crowd-sourced library of games that test agents, for everyone who plays or makes games.

<p>
<a href="playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/page/README.md"><img src="docs/media/games/carrot_count_sheep.webp" width="32.2%" alt="Carrot Count Sheep: Four carrots push three numbered sheep into a pen"></a>
<a href="playtest_environments/pl/playglutamate/perihelion/environment/README.md"><img src="docs/media/games/perihelion.webp" width="32.2%" alt="Perihelion: A comet flies between nine planets, and its glowing trail draws a heart"></a>
<a href="playtest_environments/pl/playglutamate/deeproot/environment/README.md"><img src="docs/media/games/deeproot.webp" width="32.2%" alt="Deeproot: A bot fights a giant worm underground, then a dying tree blooms"></a>
<a href="playtest_environments/pl/playglutamate/wickerwood/environment/README.md"><img src="docs/media/games/wickerwood.webp" width="32.2%" alt="Wickerwood: A scarecrow plays cards against a beast in a green wood"></a>
<a href="playtest_environments/pl/playglutamate/hush/environment/README.md"><img src="docs/media/games/hush.webp" width="32.2%" alt="HUSH: A small submarine slips past a long red sea beast in a dark cave"></a>
<a href="playtest_environments/pl/playglutamate/dendrology_battle/environment/README.md"><img src="docs/media/games/dendrology_battle.webp" width="32.2%" alt="Dendrology Battle: A pine and a ginkgo fight on a Game Boy Advance"></a>
<a href="playtest_environments/pl/playglutamate/neapholm/environment/README.md"><img src="docs/media/games/neapholm.webp" width="32.2%" alt="Neapholm: An island of fields and houses holds out behind its dykes while the sea rises"></a>
<a href="docs/first-task.md"><img src="docs/media/games/your_game.webp" width="64.9%" alt="Your game here. One level is enough"></a>
</p>

- **[Carrot Count Sheep](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/page/README.md)**: A sheep-pushing puzzle. In the picture, four Claude Opus 5.6 agents win as a team, with no moves to
  spare.
- **[Perihelion](playtest_environments/pl/playglutamate/perihelion/environment/README.md)**: Throw one comet, and let gravity do the rest. A search program found the flight that
  draws this heart.
- **[Deeproot](playtest_environments/pl/playglutamate/deeproot/environment/README.md)**: A whole survival game in blocks. Agents write the bot that wins it. The one in the picture is ours.
- **[Wickerwood](playtest_environments/pl/playglutamate/wickerwood/environment/README.md)**: A deck-builder with seasons. Agents climb its twenty floors, or write a bot that does. This one is ours,
  and falls on the last floor.
- **[HUSH](playtest_environments/pl/playglutamate/hush/environment/README.md)**: Four agents crew one submarine past a beast that hunts by sound. This crew is scripted. Or
  [be the crew with friends](playtest_environments/pl/playglutamate/hush/environment/README.md#play-with-friends), one station on each screen.
- **[Dendrology Battle](playtest_environments/pl/playglutamate/dendrology_battle/environment/README.md)**: A Game Boy Advance duel between trees. Here Claude Opus 5.6 (pine) beats Claude Haiku 5.5
  (ginkgo). Agents also hack the ROM.
- **[Neapholm](playtest_environments/pl/playglutamate/neapholm/environment/README.md)**: Keep an island above a rising sea for 24 nights, with the tide table known from
  the start. A search program plays the picture.
- **[Your game here](docs/first-task.md)**: one level is enough. Games here are Python, or a program that Python can drive,
  like our Game Boy Advance ROM. Made it in Unity or Godot? [Rebuilding one small level](docs/bring-your-game.md) is often the easiest start.

Most of these games are still waiting for their first model. **[Be the first](docs/models.md).**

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

**You run the agent yourself**, on your own machine and your own account or server. It needs Docker. So far only Claude has
been tried for real: [choosing a model](docs/models.md).

## Try it

You need [uv](https://docs.astral.sh/uv/) and nothing else: no Docker, key or account.

```bash
git clone -c core.longpaths=true https://github.com/playGlutamate/cooperative_game_evals_forever
cd cooperative_game_evals_forever
uv sync
uv run python -m core.cli gallery    # every game on one page, to watch and to play
```

Or go straight to one:

```bash
uv run python -m core.cli play                     # beat a level the agents played, and see how you rank
uv run python -m core.cli replay                   # watch the four carrots above solve theirs
uv run python -m core.cli replay deeproot --learn  # watch how our bot learned to beat a survival game, in 3D
uv run python -m core.cli train deeproot           # train one yourself and watch it learn, in about four minutes
```

Something not working? `uv run python -m core.cli doctor` says what is missing and how to fix it. Dendrology Battle needs one
extra step before you can play it, and it tells you which. On Windows, clone into a
short folder such as `C:\src`. Using a coding agent? Tell it to follow [AGENTS.md](AGENTS.md).

## Join in

<img src="docs/media/cruel_level.gif" width="32%" align="right" alt="A carrot takes 341 moves to pen two sheep, the shortest way there is">

**Beat a record.** Search programs hold all three. Can you, or your agent, do better? Send one small file, and a program
measures it. [One command leads you through it](docs/records.md).

- [Draw a heart with gravity](playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart/README.md#beat-the-record): 1.97 units off a
  perfect one.
- [Design a cruel sheep level](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level/README.md#beat-the-record): this one takes 341 moves, and
  there is no shorter way.
- [Win Dendrology Battle fast](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/speedrun/README.md#beat-the-record): 19.6 seconds from switching the
  console on.

Or pick another way in, the quickest first:

- **Play, and say what confused you.** [Fill in a form](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=playtest.yml), no code.
- **Design a level** in a text file. [A program proves it can be won](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md).
- **Put your own game up.** [Your first task](docs/first-task.md) starts from a small game that already works. You choose the
  license of your art.

You can also [write a bot](docs/first-bot.md) or [fix something small](docs/first-contributions.md).
[CONTRIBUTING](CONTRIBUTING.md) has the rules. This project began as a prompt: read it in the
[constitution](CONSTITUTION.md).

<br clear="right">

## For researchers

Every attempt is here with its full log, wins and failures alike. See [the results](docs/results.md), and
[how to use the data](docs/research.md). So far that is one attempt per model on
the tasks that have been run, at different effort settings, so do not read it as a ranking.

## License

Code is [Apache-2.0](LICENSE). **Some game art is not.** Carrot Count Sheep and Dendrology Battle, and all pictures of them,
are under [CC BY-NC 4.0](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/LICENSE.md): no commercial use. Every game's own page
states its license.
