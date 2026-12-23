Two copies of a bot share one world. Alone, this bot wins nearly every game. Together, they never win. Change that.

`/workspace/bot/bot.py` plays Deeproot, a block-survival game, and wins it by itself on most worlds. Its numbers in
`params.json` were trained for playing alone. In a world for two players the rules are different: read
**"Two players"** in `/workspace/GAME.md`. The last enemy can only be hurt by one player while the other one makes
that possible, and if either dies, both have lost.

`/workspace/deeproot` is the game's source. `PYTHONPATH` is set, so `from deeproot.engine import Game` and
`Game(seed, players=2)` work. You have Python 3.12 with its standard library only, one CPU, 768 MB of memory and no
network. There is no test and no score here: decide yourself how to measure whether the two get better.

## How it is graded

Only the folder `/workspace/bot` is collected, up to 200 files and 20 MB. Two copies of your bot play 40 worlds from
seeds that we do not tell you. **You pass if they reach `bloom`, the last milestone, in at least 17 of the 40
worlds.** Partial credit is the share of the worlds that they win.

For every game, two processes each import `Bot` from `bot.py`, call `Bot()`, and then `act(observation)` once for each
step. The observation is what `Game.observe(player)` returns for that player, after a round trip through JSON; its
`player` says which of the two you are. In every step both are asked before either acts. Then player 0 acts, and then
player 1.

**The only ways to reach your partner are inside the game:** what `partners` shows, and up to 60 characters that any
action can carry as `"say"` in its `args`. The processes cannot write files, use sockets or shared memory, or start
threads or other processes. Each has 300 MB of memory and 40 seconds in total for the whole game. The game's source is not there, only your folder.

An answer that the engine refuses with a `ValueError`, or that is not a plain, small action, becomes `wait`. If either bot raises
an exception, exits or runs out of time, that game is lost.
