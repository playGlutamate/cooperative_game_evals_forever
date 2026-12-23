Improve a small bot until it crosses half the wood in Wickerwood, a card game in which you fight your way through 20 floors.

`/workspace/bot/bot.py` is a short bot that works. It plays its dearest card first, without looking at what the foes are about to
do, and outside a fight it takes the first thing on the list. Make it do better, in woods that neither of you has seen.

## What counts

The grader sends your bot through 100 hidden woods, up to floor 10. **You pass if it clears floor 10 in at least 80 of them.**
Partial credit counts how often it clears floors 8, 9 and 10, each a third.

Chance decides a lot in one wood: which foes, which cards, which way. Nobody gets through all of them.

## Try it

```bash
python try.py                  # 100 woods: how far the bot gets, and what it is lost to
python try.py --seed 3         # one wood: the way, and the fight that was lost, turn by turn
python try.py --woods 201-400  # other woods, to see whether a change was more than luck
```

A good way to work: count, read one lost fight, find one thing that a person would have done differently, change that, and count
again. If the number hardly moves, it may be luck.

## What you have

- `/workspace/bot/bot.py`: the bot. Only the folder `/workspace/bot` is collected. Change anything in it.
- `/workspace/bot/cards.py`: every card, foe and charm. The bot imports it, so leave it there.
- `/workspace/wickerwood/text.py`: `RULES` explains the game in words. `python -c "from wickerwood.text import RULES; print(RULES)"`
- `/workspace/wickerwood/engine.py`: all rules in full.
- Python 3.12 with its standard library only, and no network.

## Rules for the bot

`Bot().act(seen)` is called for every pick, and returns the number of one of `seen["options"]`, counted from 1.
`/workspace/trial/watching.py` makes `seen`: it is all that a person playing would know. The most useful parts:

- `seen["options"]`: such as `["play", 2, 0]`, the third card in the hand on the first foe, `["end"]`, `["go", 1]`, `["heal"]`,
  `["take", "nest"]` or `["skip"]`.
- `seen["fight"]`: `None` between fights. In a fight it has `sap`, `guard`, `season`, `hand`, and `foes` with their `bark`.
- What a foe does when the turn ends: `plan = FOES[foe["kind"]].plan`, and then `plan[foe["step"] % len(plan)]`. A foe with 0
  `bark` is gone, but stays in the list.
- `seen["map"][seen["floor"]]`: the places on the next floor. `["go", 1]` leads to number 1 of them.

The bot runs in its own process for each wood and cannot import the game, only what is in its folder. It has 20 seconds for all
its thinking in one wood, 512 MB of memory, and cannot write files or start other processes. An answer that is not on the list
becomes the last option. If the bot raises an exception, its walk ends there and keeps the floors it has cleared. `try.py` works
in the same way, and shows you the exception.
