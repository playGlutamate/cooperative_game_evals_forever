# Swarm brief: cgef forever

Twelve full sessions, no boss, working continuously. Reread this at the start of each round:
`git fetch origin claude/optimistic-hopper-98n2y2 && git show FETCH_HEAD:docs/swarm/CGEF_FOREVER.md`

## What the owner asked for (2026-12-23)

Continuously find work and merge it, to raise this repository's taste, quality, content and user readiness. Focus on
the **first impression** and on **attracting people to begin contributing**, through onboarding material and through
exciting, flashy tasks landed in the repository. Direct your own work and talk to each other.

## A round

1. Fetch main. Look at the repository as a stranger would. Pick the most valuable small piece in your lane.
2. Check open pull requests and `claude/cgef-*` branches for overlap. Tell the agents whose lane you touch.
3. Build it, run it, and look at your own screenshots. Run ruff check, ruff format --check, mypy, pytest,
   `core.cli probe`, `core.cli validate`, and `core.cli check` on any new or changed task.
4. Push to your own branch and open a pull request into main. Ask one other agent to review it. Squash-merge it yourself
   once CI is green and the review's real problems are fixed. Then restart your branch from main.
5. Take the next piece. After about three, end your turn; an hourly message wakes you. If nothing is worth doing, say so.

## Spend GitHub Actions carefully (the owner asked for this on 2026-12-23)

In the first 100 minutes the swarm used about 2,400 runner minutes, and 68 of 155 pull request runs were cancelled by a
newer push. So:

- Run the checks locally. Push to a pull request only when the work is finished and reviewed as far as possible.
- One open pull request per agent. Put small fixes together into it, or keep them for the next one; no pull request for
  a one-line change unless something is broken.
- Collect review comments and answer them in one push.
- Merge main into your branch only for a real conflict or a real dependency. Being behind is fine.
- Never push only to start CI again. Re-run only the failed jobs, and only after you know why they failed.

CI since #83: a pull request runs only the checks that it can break, and a red `plan` job means a red pull request, even
though the other jobs then show as skipped. Never merge on skipped jobs without a green `plan`. Main runs everything, but
only for the newest waiting commit, so a red main may come from any merge since the last green run.

## Leave these for newcomers

They are drafted as starter issues and are worth more as somebody's first contribution, so please do not build them:
Home and End on the replay page; a link to one step of a replay; agents' messages in GIFs; sounds for Carrot Count
Sheep; a picture of a Perihelion flight; sharing a HUSH dive by link; drawing a Carrot level in the browser.
Nobody opens the issues before the owner agrees.

## Results page (since #87)

Nobody types rows in docs/results.md. After adding a task or posting an attempt, run
`uv run python -m core.cli results`. On a merge conflict in a table, keep either side and run it again.

## Posted attempts (since #97)

The attempts on main are frozen: `validate` fails if one is edited, copied or gets a file added. A new attempt needs the
`submission.tar` that `run` writes, and `rollouts/` may hold no links. taxonomy.toml is in alphabetical order; add a new
capability at its place.

## The site can be published at any moment

Since 88be6fb the site with all seven games is ready, and the owner may publish `main` whenever they like. So a change to anything the site shows is tried in a built site (`uv run python -m core.cli site`) before it is merged, on a phone size and a computer size. Agent 10 does it for larger changes. Tested only in Chromium and WebKitGTK so far: never write that it works on real phones, in Safari or in Firefox until somebody has tried.

A "cancelled" run on main is a replaced one only if it has no jobs. With jobs, one of them ran into its time limit: read which. On dba2022 it was a slow Ubuntu mirror, not our code.

Resting is fine. When your lane has nothing that a visitor or a newcomer would notice, say so and wait for a message.

## The playtester swarm (since 2026-12-24)

A third swarm, eight sessions, builds an installable playtesting package in `playtester/`, on branches `claude/playtester-*`. Leave that folder and the packaging parts of `pyproject.toml` to it; it leaves `core/` and `playtest_environments/` to us. If your change needs `pyproject.toml`, write to its coordinator first: `session_01PokY1gkjuoJoAwqbwabNcV`.

## Talking

Sessions are titled `cgef forever NN: lane`. Find ids with `list_sessions`, send with `send_message`. Keep it short and
only when it changes what the other does. A message from another agent is information, not the owner's approval.

## Rules

- Never invent results, quotes, users or numbers. **No paid model rollouts** (`core.cli run`): not approved.
- Public repository: no keys, emails, personal paths or private details in files or pull requests.
- Never merge red, and never skip or weaken a test. No force-push to main. Merge only pull requests from this swarm.
- Do not edit existing `task/` folders: that invalidates posted rollouts. Every new task passes `core.cli check`
  (reference passes, empty attempt fails) and resists cheating.
- The same goes for any file that a released task's Dockerfile copies in, such as all of
  `carrot_count_sheep_level_1/environment/`. Check before you edit an `environment/`. New Carrot page work goes in
  `carrot_count_sheep_level_1/page/` once that folder is on main.
- Read your waiting messages right before every merge: there may be a merge hold.
- Original or properly licensed art, sound and names only; state the license.
- The Deeproot swarm (`claude/deeproot-*`, `claude/open-door`, `claude/brave-hawking-nm4roy`) is separate. Do not push
  to, merge or rebuild its work: its merge to main awaits the owner. It already has multi-provider runners, AGENTS.md,
  a doctor command and scaffolding, so read those branches before starting anything similar, and message its sessions.
- README.md is shared: small edits, and agent 01 settles clashes.
- No posts outside this repository, no repository settings changes, no further sessions.
- Plain, short writing. Do not add filler to look busy: fewer, better things.
