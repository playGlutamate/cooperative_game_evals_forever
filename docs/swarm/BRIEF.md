# Swarm brief: Deeproot and the open door

Three agents, each a full session with its own branch, work on this repository continuously. A coordinator session
integrates. Read this file at the start of every round: it changes.

## What the owner asked for

1. Keep authoring new tasks, inspired by METR's Time Horizon 2 suite. **The focus is the Minecraft Bot family**: an
   agent builds a bot that plays a whole block-survival game, start to finish, on its own. Slay the Spire style
   deck-building through a text interface is the second inspiration, for later.
2. **Priority on visual flair.** Somebody who sees ten seconds of a bot's run should want to clone the repository.
3. Keep improving onboarding for new users with weaker agents, or with OpenAI, MuseCode or any other agent.

What makes the Minecraft Bot family hard, in the owner's words: no metric is handed over at every step, so agents must
**construct their own evaluation criteria** while planning, coding and debugging over a long horizon; the final score
is still objective. METR's post could not be read from our machines. Do not state facts about it beyond this section.

## The game: Deeproot (working title)

An original block-survival game in our own engine. You wake beside a sapling. You gather, craft, survive the nights, dig
to the Rootworld, and defeat the boss that is killing the tree. Then the tree blooms: that is the winning shot.

- **Original only.** No Minecraft name, textures, sounds, creature designs, recipes tables or code. Describe it as "a
  block-survival game". "Inspired by METR's Minecraft Bot tasks" is fine in prose as a credit.
- Folder: `playtest_environments/pl/playglutamate/deeproot/`, same layout as the other two environments.
- Extends `interfaces.GameEnvironment` and keeps its laws: deterministic from seed and actions, complete JSON state,
  no clock, network or display. Python 3.12, standard library only at runtime (Pillow allowed for `render_png`).
- Worlds come from a seed. A bot must win on seeds it has never seen, so hard-coded routes fail.
- Small enough to train in: aim for at least 2,000 steps a second on one CPU without rendering, in under 768 MB. Start
  near 64 x 64 blocks and 40 to 48 high. Measure it, and write down the measured number.
- A full win should be long: thousands of actions, through a chain of milestones that cannot be skipped.

Milestones, in order: `wood`, `workbench`, `stone_tools`, `first_night`, `iron`, `armour`, `rootworld`, `boss_down`,
`bloom`. The score is milestones reached, then fewer steps. Only `bloom` is a win.

### Contract between the game and the pictures: the film

A run is exported as one JSON file, so the renderer never needs game rules or world generation. The world agent writes
it, the spectacle agent plays it. **Changing it needs a message to the other agent first.**

```jsonc
{
  "schema": "deeproot-film/1",
  "seed": 7,
  "size": [64, 48, 64],                 // x, y (up), z
  "palette": ["air", "dirt", "grass"],  // block names; index = id
  "blocks": [[0, 5120], [1, 300]],      // start world, run-length [id, count], order: y, then z, then x fastest
  "frames": [{
    "step": 0, "day": 0.25,             // day: 0 midnight, 0.5 noon
    "player": {"pos": [x, y, z], "yaw": 0, "pitch": 0, "health": 20, "food": 20, "held": "wood_axe", "act": "mine"},
    "mobs": [{"id": 3, "kind": "husk", "pos": [x, y, z], "yaw": 0, "health": 8, "act": "walk"}],
    "set": [[x, y, z, id]],             // blocks changed since the frame before
    "inventory": {"log": 3},            // only when it changed
    "events": [{"kind": "milestone", "name": "wood"}]
  }],
  "result": {"status": "won", "steps": 5120, "milestones": ["wood"]}
}
```

`core replay` must also show something sensible for this game, but the film is the showpiece.

## Lanes

Each agent stays in its own files. To touch another lane's files, ask that agent first.

### 1. World and bot — branch `claude/deeproot-world`
Owns `deeproot/environment/` except `web/`, and the bot tasks in `deeproot/derived_tasks/`.

1. The engine and the film export. **Push a small playable slice with a real film early**; the others build on it.
2. A reference bot that wins the entire game on unseen seeds, with nobody touching it. "Trained" must be true: a
   planner for the long horizon with skills or parameters really tuned by a training loop, which ships with its curve
   and checkpoints, so a run by an early checkpoint can be compared with a late one.
3. `build_the_bot`, the flagship: the workspace has the game and an empty `bot.py`. The verifier plays it on hidden
   seeds, in a subprocess. No score is handed to the agent; it must make its own evaluation. The prompt says so.
4. Then more tasks: a first-night ladder, play it yourself by tools, diagnose and fix a broken bot, train under a step
   budget, two bots sharing one world. Vary what is measured; do not post the same task in five sizes.

### 2. Spectacle — branch `claude/deeproot-spectacle`
Owns `deeproot/environment/web/`, `deeproot/environment/assets/`, `docs/media/deeproot*`.

1. A 3D film player in the browser that opens from one file: real lighting, ambient occlusion, a sky that turns from
   dawn to night, water, torches that light caves, particles when blocks break, creatures that move, a cinematic
   camera that cuts between follow, orbit and wide shots, milestone cards, and the bloom at the end. Start on a
   synthetic film that follows the contract, and say plainly that it is synthetic wherever it shows.
2. "Watch it learn": an early checkpoint and a late one side by side in the same world, with the real training curve.
3. A live mode: play by keyboard, or watch a bot live.
4. Loops for the README, and tasks about seeing: play from pixels, find a place from pictures, build to a drawing.

Original art, pixel or procedural, with its license stated. Look at your own screenshots, at phone and desktop size,
before you call anything done. Libraries must be vendored with their license; no CDN. Respect `prefers-reduced-motion`.

### 3. Open door — branch `claude/open-door`
Owns the runner side of `core/`, `README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `docs/` except `docs/swarm/`.

1. Any agent can attempt a task. Put the model behind a small interface in `core/`, keep the Claude path as it is, and
   add an OpenAI-compatible one (base URL and key from the environment, so local models work too). Then a
   way for outside command-line agents (Codex, MuseCode and others) to join, for example over MCP. Look up how each
   one really works; if you cannot confirm it, leave it out or say so.
2. **Isolation must hold for every one of them.** An agent with its own shell on the host is not isolated. Such runs
   must be recorded as a different harness and never sit in the same results column.
3. First five minutes: one command that says what is missing and how to fix it, one that lets a newcomer play or watch
   something with no Docker, key or account, and a scaffold for a new environment and task that passes `check`.
4. `AGENTS.md`: short, literal steps a weak model can follow, each with the exact command and what success prints.
   Test instructions by following them to the letter in a fresh clone.
5. Starter tasks that weak agents can pass in part, with partial progress visible in the verdict.

## Rules

- **Never invent a result.** No made-up rollouts, scores, curves or timings. Unrun or stubbed is written as such. The
  models' results in the README come from real rollouts only.
- **Do not run paid model rollouts** (`core.cli run`): they use the owner's plan, and the owner has not approved that.
- Never commit keys, personal paths, emails or session links in files. This repository is public.
- Never skip, weaken or delete a test to get green. Every task must pass `core.cli check`: the reference solution
  passes and an empty attempt fails. Think about how an agent would cheat the verifier, and test that it cannot.
- Any edit in an existing `task/` folder invalidates its posted rollouts. Leave the thirteen released tasks alone.
- Push only to your own branch. **No pull requests and no pushes to `main`** until the coordinator says that the owner
  has approved it. Merge `origin/claude/brave-hawking-nm4roy` (the integration branch) into yours at each round's start.
- Small finished pieces, pushed often. Writing for the repository is plain and short, like the files already here.
- Use your own judgment and do not start further sessions.

## Rounds

One round is one finished, pushed piece. Then message the coordinator in under ten lines: what now works, how you
checked it, what is not checked, the commit, and what comes next. Then **take the next piece without waiting**. When you
have finished about three pieces, end your turn; the coordinator wakes you every hour with news. Message the other agents
directly when your work affects theirs.

## Machine notes

- `uv sync --all-extras`, then `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -n auto`.
- Docker is installed but not started: `nohup dockerd >/tmp/dockerd.log 2>&1 &`, then wait a few seconds.
- Chromium and Playwright (Node) are installed. Never run `playwright install`.
- `api.openai.com` is blocked and there is no key. Test against a local stub server, and say that it was a stub.
