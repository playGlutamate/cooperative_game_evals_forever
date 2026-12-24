Write a partner that can win a fight beside players it has never met.

Two players stand in the lair of a giant worm, well armed, and it has just woken. **Neither can kill it alone.** Its shell opens only
while one of them *holds the root* in the middle of the lair, and then only to the sword of the *other* one. If either dies, both
have lost.

You write one of the two. The other is a stranger, a scripted player with its own habits, which you cannot change. Find out in each
fight what kind of player stands beside you, and do what is missing.

## What counts

The grader plays 144 fights in hidden worlds: 12 with each of 12 hidden strangers. A fight is won when the worm is dead within 200
steps and both live. **You pass with 124 wins or more.** Your score is the share of fights won.

Your bot is not told who it is beside. The hidden strangers are none of the three that you can practise with, but they differ in the
same kind of things:

- what they want to do: hold, strike, or change between the two, for reasons of their own;
- whether they care about what you do or say, and how soon. Those who listen look for the word `hold` or `strike` in what you say,
  and do that;
- whether what they say about themselves is true;
- how well they play: some lose steps, some do not dodge the worm.

Each of them keeps to its habits for the whole fight.

## Try it

```bash
python try.py                             # ten fights with each of the three open strangers
python try.py --stranger holder --seed 3  # one fight, told step by step
python try.py --fights 40                 # more fights, before you trust a difference
```

The open strangers are in `trial/strangers.py`. Read them, and write others there: a partner that wins only beside these three will
not pass.

## What you have

- `bot/bot.py`: your partner. The one that you get only stays near the stranger, and wins no fight.
- `bot/planner.py`: how to fight. It looks some steps ahead, dodges the worm, strikes, and spares the hands at the root. It is good
  enough to pass: most fights are lost because the time runs out while both do the same thing. It uses `fighter.py` and `worm.py`.
  You may change them.
- `GAME.md`: the rules. You need "Two players", "For programs" and what "Danger" says about the Gnaw, which is the worm.
  Player 0 always acts before player 1, and you can be either.
- `deeproot/engine.py`: all rules in full. Look for `_hold`, `_boss_turn` and `_wound_boss`.
- Python 3.12 with its standard library only, one CPU, 768 MB of memory and no network. You have 90 minutes.

## Rules for the bot

Only the folder `/workspace/bot` is collected. In every step both players are asked before either acts. `Bot().act(observation)` gets
what `Game.observe` returns for your player, and returns one action, such as `{"name": "hold"}` or
`{"name": "move", "args": {"dir": "north", "say": "strike"}}`.

The bot runs in a process of its own for each fight and cannot import the game or the strangers. It has 20 seconds for all its
thinking in one fight, of which the planner needs about 3, 512 MB of memory, and cannot write files or start other processes. An answer that is not an action becomes
`wait`. If the bot raises an exception, that fight is lost. `try.py` works in the same way, and shows you the exception.
