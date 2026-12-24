# Your first bot

From a bot that does nothing to one that beats our `greedy` player in [Wickerwood](../playtest_environments/pl/playglutamate/wickerwood/environment/README.md),
a card game. It takes seven small steps. Do them in order, and compare what you see with what is written here. You need
[uv](https://docs.astral.sh/uv/), and no Docker, key or account.

What you learn here is less about cards than about **measuring**: how to see whether a change made a bot better, and when a number says nothing.

A test follows this page to the letter, so what it says works, and the numbers are real.

## 1. Set up, and look at the game

Run this in the root of the repository:

```bash
uv sync
uv run python -m core.cli play wickerwood --moves "1,1,1"
```

You should see a fight, and a list that starts with `Pick one:`. A walk through the wood is a row of such picks. You cross 20
floors, and on the last one waits the Feller. If your bark falls to 0, you have lost.

To play it yourself, run `uv run python -m core.cli play wickerwood`. That keeps running until you press Ctrl+C.

## 2. Write a bot that does nothing

Create `my_bot.local.py` with this:

```python
class Bot:
    def act(self, seen):
        return len(seen["options"])
```

`seen` is everything a player may know. `seen["options"]` is the list of what can be done now. `act` returns the number of one
of them, counted from 1. This bot takes the last one, which in a fight ends the turn. Git ignores files with `.local.` in their
name, so nobody else will see it.

Send it through one wood:

```bash
uv run python playtest_environments/pl/playglutamate/wickerwood/first_bot/try_bot.py my_bot.local.py --seed 1
```

The last line is `Lost: 0 of 20 floors cleared`. That is right: it never played a card.

## 3. Make it hit

Create `my_bot.local.py` with this, in place of what was there:

```python
from wickerwood.cards import CARDS


def total(effects, name):
    """How much of one thing a card does. An effect is a name, an amount, and sometimes how many times."""
    return sum(e[1] * (e[2] if len(e) == 3 else 1) for e in effects if e[0] == name)


class Bot:
    def act(self, seen):
        if seen["fight"] is None:
            return 1
        worths = [self.worth(seen, option) for option in seen["options"]]
        return worths.index(max(worths)) + 1

    def worth(self, seen, option):
        if option[0] == "end":
            return -1
        card = CARDS[seen["fight"]["hand"][option[1]]]
        return total(card.does, "hit") + total(card.does, "hit_all")
```

In a fight it now plays the card that hits hardest. Outside a fight it takes the first option.

## 4. Measure it

One wood can be lucky. Walk through 50, and let `greedy` walk through the same ones:

```bash
uv run python playtest_environments/pl/playglutamate/wickerwood/first_bot/try_bot.py my_bot.local.py --seeds 1-50 --against greedy
```

You should see:

```
my_bot.local.py: 6.6 of 20 floors on average, give or take 0.9. Won 0 of 50 woods
greedy: 8.0 of 20 floors on average, give or take 1.0. Won 0 of 50 woods
my_bot.local.py clears 1.4 floors less than greedy, give or take 1.3: a real difference
```

There are also lines that say in what kind of place the walks were lost. "Give or take" is how far a number could easily be off,
because these 50 woods were kinder or harsher than others. Your bot is 1.4 floors behind, which is more than 1.3, so that is
hardly luck: `greedy` is better.

## 5. Read a walk that was lost

A number says how good a bot is, but not why. So read one walk:

```bash
uv run python playtest_environments/pl/playglutamate/wickerwood/first_bot/try_bot.py my_bot.local.py --seed 1
```

Look at the last turn: `left in hand Bark Up, Windfall, Frostbite; guard 0 against blows of 20`, with 9 bark left. Two turns
earlier it was the same, with Nest. Bark Up and Nest give guard, which stops blows. The bot had them and did not play them: it
cannot see that it is about to be hit. That is a reason to lose that we can do something about.

## 6. Change one thing, and measure again

Change one thing at a time. If you change two and the number goes up, you do not know which one helped.

Our one change: guard counts too, but only as much as the foes are about to hit for. A blow that is stopped counts twice, because
lost bark does not come back after the fight.

In `my_bot.local.py`, change this:

```python
from wickerwood.cards import CARDS
```

to this:

```python
from wickerwood.cards import CARDS, FOES
```

In `my_bot.local.py`, change this:

```python
        return total(card.does, "hit") + total(card.does, "hit_all")
```

to this:

```python
        hits = total(card.does, "hit") + total(card.does, "hit_all")
        missing = max(0, self.blows(seen) - seen["fight"]["guard"])
        return hits + 2 * min(missing, total(card.does, "guard"))

    def blows(self, seen):
        """What the foes will do when this turn ends. Each repeats its plan, and `step` says where it is."""
        coming = 0
        for foe in seen["fight"]["foes"]:
            if foe["bark"] > 0:
                plan = FOES[foe["kind"]].plan
                move = plan[foe["step"] % len(plan)]
                times = sum(e[2] if len(e) == 3 else 1 for e in move if e[0] == "hit")
                coming += total(move, "hit") + times * foe["vigour"]
        return coming
```

```bash
uv run python playtest_environments/pl/playglutamate/wickerwood/first_bot/try_bot.py my_bot.local.py --seeds 1-50 --against greedy
```

You should see `9.0 of 20 floors on average`, up from 6.6. That is more than `greedy`, but only by 1.1 floors, give or take 1.6. So
the last line says `too close to tell`: nobody knows yet whether you beat `greedy`, or had luck.

## 7. Measure on more woods

Four times as many woods make "give or take" half as large, so take 400. Take new ones, too: you looked at wood 1 to find your
change, and a change can fit the woods that it was made for.

```bash
uv run python playtest_environments/pl/playglutamate/wickerwood/first_bot/try_bot.py my_bot.local.py --seeds 1001-1400 --against greedy
```

The last line should say `1.0 floors more than greedy, give or take 0.5: a real difference`. Your bot beats `greedy`.

Now the same two bots on ten woods only:

```bash
uv run python playtest_environments/pl/playglutamate/wickerwood/first_bot/try_bot.py my_bot.local.py --seeds 11-20 --against greedy
```

Here your bot clears **less** than `greedy`, though it is the better one. Whoever had measured only these ten could have thrown
the better bot away. It is not a rare accident: we cut the woods 1 to 400 into forty groups of ten, and in 12 of the 40 the better bot did
worse.

- Compare two bots on the same woods, as `--against` does. Then a harsh wood is harsh for both.
- If you try many changes on the same woods, one of them will look good by luck. Before you believe it, measure once more on
  woods that you never used.

## Go on alone

Your bot hardly ever wins a wood yet. The way on is always the same: measure, read a lost walk, change one thing, measure again. The
line `lost in` says where to look first. `cards.py` in the game's folder has every card and foe, and `RULES` in `text.py`
explains the words.

These tasks ask the same of a model, each step harder than the one before. You can sit down in its place, too: their pages say how.

| Step | Wickerwood, cards | Deeproot, blocks |
|---|---|---|
| Find the one mistake of a small bot | | [`safe_till_dawn`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/safe_till_dawn): hide until sunrise |
| Improve a small bot, with a command that tells why it lost | [`halfway_bot`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/halfway_bot): cross half the wood | [`night_bot`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/night_bot): survive one night |
| Win the whole game, with no help at all | [`build_the_walker`](../playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker) | [`build_the_bot`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/build_the_bot) |

In [`teach_a_worm`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/teach_a_worm) nobody writes the rules: you train a
worm with a search until it crawls.

In [`help_a_stranger`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger) your bot fights beside players it
has never met, and has to find out what they need.

In [`strange_island`](../playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_island) every island has recipes of its own, and
your bot has to find them out while it plays.
