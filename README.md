# cooperative_game_evals_forever

**Put up one level of your game. AI agents play it, build on it, and tell you what was fun and what was confusing.**

An open source, crowd-sourced library of games that test agents, for everyone who plays or makes games.

![Three bots fight the same giant worm in the same world. Two fall, and the trained one wins and makes a dying tree bloom](docs/media/deeproot_learning.webp)

*Three bots in the same world of [Deeproot](docs/results.md#deeproot), our own block-survival game. Only the trained one
wins here. On 200 worlds that it had not trained on, it wins 188, and the hand-written one 111.*

<p>
  <img src="docs/media/four_carrots.gif" width="42.5%" alt="Four Claude Opus 5.6 agents, one carrot each, push three numbered sheep into a pen and win">
  <img src="docs/media/pine_vs_ginkgo.gif" width="55.7%" alt="Claude Opus 5.6 beats Claude Haiku 5.5 in a Game Boy Advance battle between a pine and a ginkgo">
</p>

*Recorded attempts by models. Left: four separate agents, one carrot each, with no moves to spare. Right: Claude Opus 5.6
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

You need [uv](https://docs.astral.sh/uv/) and nothing else: no Docker, key or account.

```bash
git clone -c core.longpaths=true https://github.com/playGlutamate/cooperative_game_evals_forever
cd cooperative_game_evals_forever
uv sync --all-extras
uv run python -m core.cli doctor    # what works on your machine, and how to fix what does not
```

Then pick one. Each opens a page in your browser, and Ctrl+C stops it:

```bash
uv run python -m core.cli gallery                  # every game on one page, to watch and to play
uv run python -m core.cli play                     # beat the level that the agents played
uv run python -m core.cli replay                   # watch the four agents above solve it together
uv run python -m core.cli replay deeproot --learn  # watch a bot learn a whole survival game, in 3D
```

On Windows, clone into a short folder such as `C:\src`, because some recorded attempts have long names.

Using a coding agent? Tell it to follow [AGENTS.md](AGENTS.md).

## Games

<table>
<tr>
<td width="50%" valign="top">
<img src="docs/media/mouse_only.gif" width="100%" alt="Claude Opus 5.6 wins Carrot Count Sheep from screenshots, with only a mouse">
<br><b><a href="playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/README.md">Carrot Count Sheep</a></b> · <a href="docs/results.md#carrot-count-sheep-level-1">7 evals</a>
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
<img src="docs/media/deeproot_pair.webp" width="100%" alt="Two pairs of bots fight the same worm. The pair that talks wins, and the other pair keeps getting in each other's way">
<br><b><a href="playtest_environments/pl/playglutamate/deeproot/environment/README.md">Deeproot</a></b> · <a href="docs/results.md#deeproot">10 evals</a>
<br>A block survival game, from the first log to the worm that eats the roots. Agents build bots that win it alone, repair
them, and teach two of them to win together.
</td>
<td width="50%" valign="top">
<img src="docs/media/wickerwood_learning.webp" width="100%" alt="Two bots walk the same wood. One falls on floor 17, the other on floor 20">
<br><b><a href="playtest_environments/pl/playglutamate/wickerwood/environment/README.md">Wickerwood</a></b> · <a href="docs/results.md#wickerwood">4 evals</a>
<br>A deck-builder with seasons, played by picking numbers from a list. Agents climb its twenty floors, find the best line
in a fight, or write a program that does.
</td>
</tr>
</table>

## Add your game

One self-contained level is enough, and your game stays yours: you choose the license of its art.
**[Start with CONTRIBUTING](CONTRIBUTING.md)**.

To write a bot, and learn how to tell whether it got better, follow [your first bot](docs/first-bot.md).

To see how the pieces fit, read the [architecture](docs/architecture.md). To see why this exists, read the
[constitution](CONSTITUTION.md), the prompt it began as.

## Results

![Passes and minutes per attempt for Claude Opus 5.6 and Claude Haiku 5.5 on every task](docs/media/results.svg)

One attempt per model per task, so this shows that the tasks work, not how the models rank. Every attempt is here with
its full log, wins and failures alike. [What each task asks, and how each attempt went](docs/results.md).

```bash
uv run python -m core.cli list                                          # every task: how long, what it needs, who tried it
uv run python -m core.cli replay play_visual --model haiku              # watch an attempt
uv run python -m core.cli run basic_play_test --model claude-haiku-5-5  # make your own
```

Making your own needs Docker and a model: a logged-in [Claude Code](https://code.claude.com), or any OpenAI-compatible
server with `--model openai:<name>`, including one on your own machine. It uses your plan, credits or server. The
OpenAI-compatible path has only been tested against a stand-in so far: see [choosing a model](docs/models.md). Codex and
other agents can take part through MCP with `core.cli join`, in a results table of their own.

## License

Code is [Apache-2.0](LICENSE). **Game art is not.** Each environment states its own art license. Carrot Count Sheep art
is by PlayGlutamate under [CC BY-NC 4.0](playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/LICENSE.md):
no commercial use. The Dendrology Battle ROM, with its art and music, is under
[the same license](playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/README.md). That includes pictures of the game in tasks, rollouts and this page.
