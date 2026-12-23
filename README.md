<h1><img src="docs/media/banner.svg" width="100%" alt="Cooperative Game Evals Forever. Agents playtest your games."></h1>

**Put up one level of your game. AI agents play it, build on it, and tell you what was fun and what was confusing.**

An open source, crowd-sourced library of games that test agents, for everyone who plays or makes games.

<p>
  <img src="docs/media/four_carrots.gif" width="42.5%" alt="Four Claude Opus 5.6 agents, one carrot each, push three numbered sheep into a pen and win">
  <img src="docs/media/pine_vs_ginkgo.gif" width="55.7%" alt="Claude Opus 5.6 beats Claude Haiku 5.5 in a Game Boy Advance battle between a pine and a ginkgo">
</p>

*Real recorded attempts. Left: four separate agents, one carrot each, with no moves to spare. Right: Claude Opus 5.6
(pine) beats Claude Haiku 5.5 (ginkgo) on a Game Boy Advance ROM, both choosing in secret.*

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

You need [uv](https://docs.astral.sh/uv/). No key or account.

```bash
git clone https://github.com/playGlutamate/cooperative_game_evals_forever && cd cooperative_game_evals_forever
uv sync --all-extras
uv run python playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/play.py
```

Open http://127.0.0.1:8000. Win, and the page ranks you against the models that beat it.

## Games

<table>
<tr>
<td width="50%" valign="top">
<img src="docs/media/mouse_only.gif" width="100%" alt="Claude Opus 5.6 wins Carrot Count Sheep from screenshots, with only a mouse">
<br><b><a href="playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/README.md">Carrot Count Sheep</a></b> · <a href="docs/results.md#carrot-count-sheep-level-1">6 evals</a>
<br>A sheep-pushing puzzle. Agents win it without the rules, by mouse alone, or as a team of four. Then they add a new
mechanic to it.
</td>
<td width="50%" valign="top">
<img src="docs/media/turbosmak.gif" width="100%" alt="A patched Dendrology Battle ROM, where the attack TURBOSMAK wins in one hit">
<br><b><a href="playtest_environments/pl/playglutamate/dendrology_battle/environment/README.md">Dendrology Battle</a></b> · <a href="docs/results.md#dendrology-battle">8 evals</a>
<br>A Game Boy Advance duel between trees. Agents fight it, fight each other, or hack the ROM without its source. The
one-hit TURBOSMAK above is Claude Opus 5.6's work.
</td>
</tr>
<tr>
<td width="50%" valign="top">
<img src="docs/media/hush.webp" width="100%" alt="A small submarine slips past a long red sea beast in a dark cave, while its crew talks">
<br><b><a href="playtest_environments/pl/playglutamate/hush/environment/README.md">HUSH</a></b> · <a href="docs/results.md#hush">1 eval</a>
<br>Four agents crew one submarine past a beast that hunts by sound. Each sees a different screen, so they have to talk.
Above is a scripted crew: no model has tried it yet.
</td>
<td width="50%" valign="top">
<img src="docs/media/perihelion.gif" width="100%" alt="A comet in Perihelion swings around planets and threads five glowing rings in one flight">
<br><b><a href="playtest_environments/pl/playglutamate/perihelion/environment/README.md">Perihelion</a></b> · <a href="docs/results.md#perihelion">2 evals</a>
<br>Throw one comet and let gravity carry it through every ring. Agents play it from pictures alone, or track down a
planet nobody can see. No model has tried it yet: the picture is a scripted flight.
</td>
</tr>
<tr>
<td colspan="2" align="center">
<b><a href="docs/first-game.md">Your game here</a></b>
<br>One level is enough.
</td>
</tr>
</table>

## Join in

<img src="docs/media/cruel_level.gif" width="32%" align="right" alt="A carrot takes 341 moves to pen two sheep, the shortest way there is">

**Beat 341.** This level has two sheep, and its shortest win takes 341 moves. A simple search program found it. Can you, or
your agent, design a crueler one? [Send one text file](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level#beat-the-record).

Or pick a way in, the quickest first:

- **Play, and say what confused you.** [Fill in a form](https://github.com/playGlutamate/cooperative_game_evals_forever/issues/new?template=playtest.yml), no code.
- **Design a level** in a text file. [A program proves it can be won](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md).
- **Fix something small.** [Jobs with a clear end](docs/first-contributions.md).
- **Put your own game up.** [The tutorial](docs/first-game.md) goes from an empty folder to a task that agents can attempt.
  You choose the license of your art.

[CONTRIBUTING](CONTRIBUTING.md) has the rules, and [architecture](docs/architecture.md) shows how the pieces fit. This
project began as a prompt: read it in the [constitution](CONSTITUTION.md).

<br clear="right">

## Results

![Passes and minutes per attempt for Claude Opus 5.6 and Claude Haiku 5.5 on every task](docs/media/results.svg)

One attempt per model on every task run so far, Opus at high effort and Haiku at its default. So this shows that the tasks
work, not how the models rank. Every attempt is here with its full log, wins and failures alike:
[what each task asks, and how each attempt went](docs/results.md), and [how to use the data in research](docs/research.md).

```bash
# watch the four agents at the top of this page win
uv run python -m core.cli replay playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p/rollouts/claude-opus-5-6/20261223T060155Z-multi_agent_4p-claude-opus-5-6
# list every task
uv run python -m core.cli list
# make your own attempt
uv run python -m core.cli run basic_play_test --model claude-haiku-5-5
```

Making your own needs Docker and a logged-in [Claude Code](https://code.claude.com), and uses your plan or credits. The
agent runner only supports Claude models so far.

## License

Code is [Apache-2.0](LICENSE). **Game art is not.** Each environment states its own art license. Carrot Count Sheep art
is by PlayGlutamate under [CC BY-NC 4.0](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/LICENSE.md):
no commercial use. The Dendrology Battle ROM, with its art and music, is under
[the same license](playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/README.md). That includes pictures of the game in tasks, rollouts and this page.
