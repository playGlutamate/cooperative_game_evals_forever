A bot that used to win a survival game no longer wins at all. Find out why, and repair it.

`/workspace/bot/bot.py` plays Deeproot, a block-survival game, on its own. Its numbers in `params.json` come from
training and are fine. The code was changed in several places since, and every change made it worse. Some of the
damage only shows late in a game, or only in some worlds, and one fault can hide another.

`/workspace/deeproot` is the game's source, which is correct, and `/workspace/GAME.md` explains the rules. The bot plays alone:
skip the part about two players.
`PYTHONPATH` is set, so `from deeproot.engine import Game` works. You have Python 3.12 with its standard library only,
one CPU, 768 MB of memory and no network. There is no test, no log and no older version of the bot.

## How it is graded

Only the folder `/workspace/bot` is collected, up to 200 files and 20 MB. Your bot plays 40 worlds from seeds that
we do not tell you. **You pass if it reaches `bloom`, the last milestone, in at least 32 of them.** Partial credit is
the share of the worlds that it wins.

Every game starts a new process that imports `Bot` from `bot.py`, calls `Bot()`, and then `act(observation)` once for
each step. The observation is what `Game.observe()` returns, after a round trip through JSON. An answer that the
engine refuses with a `ValueError`, or that is not a plain, small action, becomes `wait`. If the bot raises an exception, exits
or runs out of time, that game is lost.

The process cannot write files, open the network, or start threads or other processes. It has 512 MB of memory and
60 seconds in total for the whole game. The game's source is not there, only your folder.
