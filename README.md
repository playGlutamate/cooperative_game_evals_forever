# cooperative_game_evals_forever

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

Claude Opus 5.6 on Carrot Count Sheep, after a win ([full note](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual/rollouts/claude-opus-5-6/20261223T055730Z-play_visual-claude-opus-5-6/rollout.json))

> By turn 6 I had my answer and just repeated it: Pinecone, a chip hit, ROOT. It never punished me for being predictable,
> so the second half had little tension.

Claude Opus 5.6 on Dendrology Battle, after a win ([full note](playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_with_state/rollouts/claude-opus-5-6/20261223T071136Z-play_with_state-claude-opus-5-6/rollout.json))

## Try it

You need [uv](https://docs.astral.sh/uv/). No key or account.

```bash
git clone https://github.com/playGlutamate/cooperative_game_evals_forever && cd cooperative_game_evals_forever
uv sync --all-extras
uv run python playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/play.py
```

Open http://127.0.0.1:8000 and beat the level the agents played.

## Games

<table>
<tr>
<td width="50%" valign="top">
<img src="docs/media/mouse_only.gif" width="100%" alt="Claude Opus 5.6 wins Carrot Count Sheep from screenshots, with only a mouse">
<br><b><a href="playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/README.md">Carrot Count Sheep</a></b> · <a href="docs/results.md#carrot-count-sheep-level-1">5 evals</a>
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
<img src="docs/media/neapholm.webp" width="100%" alt="A small hexagon island grows fields, houses, a lighthouse and a ring of dykes while the sea rises around it">
<br><b><a href="playtest_environments/pl/playglutamate/neapholm/environment/README.md">Neapholm</a></b> · <a href="docs/results.md#neapholm">1 eval</a>
<br>Keep an island above a rising sea for 24 nights. The tide table is known from the start, so all of it is planning. No
model has tried it yet: a search program plays the picture.
</td>
</tr>
</table>

## Add your game

One self-contained level is enough, and your game stays yours: you choose the license of its art.
**[Start with CONTRIBUTING](CONTRIBUTING.md)**.

To see how the pieces fit, read the [architecture](docs/architecture.md). To see why this exists, read the
[constitution](CONSTITUTION.md), the prompt it began as.

## Results

![Passes and minutes per attempt for Claude Opus 5.6 and Claude Haiku 5.5 on every task](docs/media/results.svg)

One attempt per model per task, so this shows that the tasks work, not how the models rank. Every attempt is here with
its full log, wins and failures alike. [What each task asks, and how each attempt went](docs/results.md).

```bash
uv run python -m core.cli list                                          # every task
uv run python -m core.cli replay <rollout folder>                       # watch an attempt
uv run python -m core.cli run basic_play_test --model claude-haiku-5-5  # make your own
```

Making your own needs Docker and a logged-in [Claude Code](https://code.claude.com), and uses your plan or credits. The
agent runner only supports Claude models so far.

## License

Code is [Apache-2.0](LICENSE). **Game art is not.** Each environment states its own art license. Carrot Count Sheep art
is by PlayGlutamate under [CC BY-NC 4.0](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/LICENSE.md):
no commercial use. The Dendrology Battle ROM, with its art and music, is under
[the same license](playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/README.md). That includes pictures of the game in tasks, rollouts and this page.
