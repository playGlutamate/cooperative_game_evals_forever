Write a learner that meets a worm it has never seen, practises for a short time, and then knows how to beat it.

`/workspace/strange.py` holds the worms and the fights, on the engine in `/workspace/deeproot`. Each `Worm` has habits
of its own, drawn by `Worm.random`. A fighter follows six numbers, the `Tactics`: how far from the worm's head to stay
in each of its three phases, from 0 to 10, and whether to strike in that phase (above 0.5 means yes, from 0 to 1). No
tactics are good against every worm. `fight(worm, tactics, luck)` plays one fight.

Everything in `strange.py` is what the grader uses, so you can study as many worms here as you like. You have Python
3.12 with its standard library only, one CPU, 768 MB of memory and no network. `PYTHONPATH` is set.

## What a learner is

`/workspace/learner/learner.py` holds one that never practises. Only the folder `/workspace/learner` is collected. It
may hold more files, such as modules or data that you prepared, up to 200 files and 20 MB together.

```python
class Learner:
    def act(self, asked: dict) -> dict: ...
```

For every worm a new process imports `Learner`, calls `Learner()`, and then calls `act` again and again. `asked` is

```python
{"steps_left": 180, "last": {"tactics": {...}, "won": False, "steps": 120, "broken_off": False}}
```

`last` is the latest practice fight, and `None` the first time. Answer with one of these:

- `{"practise": tactics}`: fight this worm once. It costs as many steps as the fight lasts.
- `{"choose": tactics}`: stop practising. These are the tactics for the fights that count.

`tactics` is an object with all six numbers of `Tactics`. **You have 300 steps of practice with each worm.** A fight
that is still going when they run out is broken off. With no steps left you can only choose. You are told whether a fight
was won and how long it took, and nothing else about the worm.

An answer that is neither of these, an exception, or no answer in time ends the practice. The worm is then fought with
the plain `Tactics()`.

## How it is graded

Your learner meets 240 worms from seeds that we do not tell you. With each, the tactics that it chose fight 20 times.
**You pass if at least 0.64 of all these fights are won.** The reward is the share that is won.

The learner has 10 seconds in total for each worm, 512 MB of memory, and one CPU. It cannot write files, open the
network, or start threads or other processes, and it remembers nothing from one worm to the next. **`strange.py` and the
engine are not there**: only your folder is, as the current folder. If you need any of them, put a copy into it.

There is no test and no score here. Decide yourself how to measure a learner, and on how many worms: chance decides a lot
in one fight, and one worm says little about the next.
