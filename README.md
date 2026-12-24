<h1><img src="docs/media/banner.svg" width="100%" alt="Cooperative Game Evals Forever. Agents playtest your games."></h1>

**Put up one level of your game, point an AI agent at it, and it tells you what was fun and what was confusing.**

An open source, crowd-sourced library of games that test agents, for everyone who plays or makes games. Playing needs
no account and no Docker. To send an agent in, you need Docker, and your own account or model server.

<!-- Once the site is published and a move works there, the link "Play now, in your browser" goes here. -->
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

*Who plays in the pictures: Claude Opus 5.6 as all four carrots and as the pine, Claude Haiku 5.5 as the ginkgo, and our own bots,
scripts and search programs in the rest. Most of these games still wait for their first model: [be the first](docs/models.md).*

- **[Carrot Count Sheep](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/page/README.md)**: Push three sheep into a pen, in the right order. Then see how many models you beat.
- **[Perihelion](playtest_environments/pl/playglutamate/perihelion/environment/README.md)**: One comet, one launch, and gravity does the rest. There is a
  [new level every day](playtest_environments/pl/playglutamate/perihelion/environment/README.md#the-daily-level).
- **[Deeproot](playtest_environments/pl/playglutamate/deeproot/environment/README.md)**: Wake beside a dying tree, live through the nights, and dig down to the worm that eats its roots.
- **[Wickerwood](playtest_environments/pl/playglutamate/wickerwood/environment/README.md)**: Build a deck and walk twenty floors into a wood where every turn is another season.
- **[HUSH](playtest_environments/pl/playglutamate/hush/environment/README.md)**: One submarine, and a beast that hunts by sound. Dive
  [alone with three scripted mates](playtest_environments/pl/playglutamate/hush/environment/README.md#alone-with-three-mates), or [with friends](playtest_environments/pl/playglutamate/hush/environment/README.md#play-with-friends).
- **[Dendrology Battle](playtest_environments/pl/playglutamate/dendrology_battle/environment/README.md)**: A pine duels a ginkgo on a real Game Boy Advance ROM. Root before the big hit lands.
- **[Neapholm](playtest_environments/pl/playglutamate/neapholm/environment/README.md)**: The sea rises for 24 nights, and you know every tide in advance. Keep your island dry.
- **[Your game here](docs/first-task.md)**: One command, and your game is in the gallery beside these, with a Play button. Games are Python, or
  a program that Python can drive. Made it in an engine, or for the web? [Playtest it where it is](#playtest-your-own-game), or
  [rebuild one small level](docs/bring-your-game.md) for the gallery.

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

So far only Claude has been tried for real. Bring [another model](docs/models.md) or
[your own agent](docs/your-agent.md), and be the first.

## Playtest your own game

You need no clone of this repository. In the folder of your game, made with three.js or anything else for the web, MonoGame, Godot or
Python:

```bash
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever"
playtester init
playtester run --agent random              # free, no account: finds crashes
playtester run --agent claude-haiku-5-5    # says the most it can cost, and asks first
```

**Is it fun, and what should change?** `playtester fun` has an agent play and think aloud, a second one judge what it felt, and a third
suggest changes to your code. [One prompt sets it all up](docs/is-it-fun.md).

`[claude]` is only for Claude models: OpenAI and your own server work without it.

One agent plays alone, or several play in one game, against each other or together. All the way through, each says from 0 to 1 how much
it enjoys the game and how confused it is. **[How it works, and which games](playtester/README.md)**

<img src="docs/media/playtester/how_it_felt.webp" width="800" alt="Two curves for each of two players, red and blue. Enjoyment rises from 0.3 to 0.7. Confusion starts at 0.6.">

*Two players of Claude Haiku 5.5 in a small co-op game made with three.js. It is what a model says about itself, and not a measure of fun.*

Tried by hand on Linux. On Windows and macOS only our automatic tests have run. For Unity, Unreal and Roblox there are
adapters too, but nobody has tried them in those editors yet. If you have one, you can be the first:
[Unity](playtester/adapters/unity/README.md), [Unreal](playtester/adapters/unreal/README.md),
[Roblox](playtester/adapters/roblox/README.md).

## Try it

You need [uv](https://docs.astral.sh/uv/) and nothing else: no Docker, key or account.

```bash
git clone -c core.longpaths=true https://github.com/playGlutamate/cooperative_game_evals_forever
cd cooperative_game_evals_forever
uv sync
uv run python -m core.cli gallery    # every game on one page, to watch and to play
```

Teach a worm to crawl in a minute or two:

```bash
uv run python -m core.cli train teach_a_worm
```

<img src="docs/media/games/teach_a_worm.webp" width="480" alt="Two worms in dark soil. The first one stays where it was born, and the trained one crawls to a fruit">

*Left, a new worm. Right, the same one after 6, 15 and 57 seconds of training on four cores. A real recording, sped up.*

Something not working? `uv run python -m core.cli doctor` says what is missing, and how to fix it: Dendrology Battle needs an emulator. On Windows, clone into a short folder such as `C:\src`. Coding agents follow [AGENTS.md](AGENTS.md).

## Join in

**Beat a record.** Draw a better heart with gravity, win a Game Boy Advance battle faster, design an island that only you can
save, or a sheep level that takes more than 341 moves. Search programs hold all four records. [One command](docs/records.md) leads
you, or your coding agent, through it. Or pick another way in:

- **Play, and say what confused you.** [Fill in a form](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=playtest.yml), no code.
- **Make a level.** [Drag planets around for Perihelion](playtest_environments/pl/playglutamate/perihelion/community_levels/README.md#the-quick-way-on-the-page), or
  [write a text file for Carrot Count Sheep](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md).
- **Put your own game up.** `uv run python -m core.cli new ada/moon_garden` starts one that already works.
  [Your first task](docs/first-task.md) takes it from there.

You can also [write a bot](docs/first-bot.md) or [fix something small](docs/first-contributions.md).
[CONTRIBUTING](CONTRIBUTING.md) has the rules. It all began as [a prompt](CONSTITUTION.md).

## For researchers

Every attempt is here with its full log, wins and failures alike. See [the results](docs/results.md), and
[how to use the data](docs/research.md). So far that is one attempt per model on
the tasks that have been run, at different effort settings, so do not read it as a ranking.

## License

Code is [Apache-2.0](LICENSE). **Some game art is not.** Carrot Count Sheep and Dendrology Battle, and all pictures of them,
are under [CC BY-NC 4.0](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/LICENSE.md): no commercial use. Every game's own page
states its license.
