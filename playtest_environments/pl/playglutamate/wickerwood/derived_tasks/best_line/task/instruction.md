# The best line

You get six fights from a card game. In each one you know everything: the foes, what they will do, and the order in which you
draw your cards. Find a way to **win each fight in time with as much bark left as possible**. Bark is your health.

You cannot play the game here. You have a shell with Python, so you may think it through by hand or write a program.
**Each fight counts by itself**, and winning one in any way already earns half of its points.

## The files

`/workspace/fights.json` has two parts. `cards` says what each card does. `fights` is a list of fights:

| Field | Meaning |
|---|---|
| `turns` | You must win in this turn or an earlier one |
| `season` | The season of turn 1. The wheel then turns on by one each turn: spring, summer, autumn, winter, spring |
| `bark`, `most_bark` | Your bark at the start, and the most that you can heal to |
| `foes` | Their names, their bark, and their `plan`: what they do on turn 1, turn 2 and so on, then from the start again |
| `cards` | All your cards in the order in which you draw them. The first five are your hand on turn 1 |

A card that says `once` leaves the fight when it is played. That makes no difference here, because you never run out of cards to
draw. No one starts with guard or anything else.

## A turn

1. You have 3 sap, and draw 5 cards.
2. You play as many cards as you like, one after the other. Each costs its `sap`. Sap that is left over is lost.
   The card first does what `does` says, in that order. If its `season` is the season at the moment when you play it, it
   then also does what `bloom` says. An `aimed` card needs a foe that still stands.
3. You end the turn. The cards left in your hand are gone for good, since you never draw them again.
4. Your damp goes down by 1.
5. The foes act one after the other, in the order of the list. For each foe that still stands:
   - its guard becomes 0;
   - it does the effects of its move, in order;
   - it loses bark equal to its burrs, and then has 1 burr less;
   - its brittle and its chill each go down by 1.
6. If you were already cracked when you ended the turn, your cracked goes down by 1.
7. The next turn starts. The season moves on, your guard becomes equal to your roots, and your thorns become 0.

You win at once when no foe has bark left, also in the middle of your turn or by burrs or thorns. You lose when your bark is 0.
Nothing goes below 0. A hand holds 10 cards at most: with 10 in hand you draw no more, and the cards stay where they are.

## What effects do

Effects are lists: a name, a number `n`, and for some hits how many times they strike.

| Yours | What it does |
|---|---|
| `hit` n, times | Hits the foe for n, that many times (once if there is no third entry) |
| `hit_all` n | Hits every foe for n |
| `hit_with_guard` n | Hits the foe for n percent of your guard at that moment, rounded down. You keep the guard |
| `burrs` n, `brittle` n, `chill` n | The foe gets n more of it |
| `pull_burrs` n | The foe loses n bark for each of its burrs, whatever its guard. Then its burrs are 0 |
| `guard` n, `vigour` n, `roots` n, `thorns` n, `sap` n | You get n more of it. Roots become guard only when a turn starts |
| `heal` n | You get n bark back, up to `most_bark` |
| `draw` n | You draw n cards |
| `turn` n | The season moves on by n, at once |

| Theirs | What it does |
|---|---|
| `hit` n, times | Hits you for n, that many times |
| `guard` n, `vigour` n | The foe gets n more of it |
| `damp` n, `cracked` n | You get n more of it, at once |

## How much a hit does

**Your hit:** start with n and add your vigour. If you are damp, take three quarters. If the foe is brittle, take one and a
half times that. Round down after each of the two. The foe's guard takes what it can, and the rest comes off its bark.

**A foe's hit:** start with n and add its vigour. If it is chilled, take three quarters. If you are cracked, take one and a half
times that. Round down after each of the two. Your guard takes what it can, and the rest comes off your bark. After each
single hit, the foe loses bark equal to your thorns, whatever its guard. A foe that falls stops hitting.

Vigour stays for the whole fight, for you and for foes. It counts for every single hit of a card or a move. How much damp,
brittle, chill or cracked there is makes no difference, only whether there is any.

## What to deliver

Write `/workspace/lines.json`: one object with the `id` of each fight and your list of plays, from the first to the one that
wins. A play is one of these:

- `"Bark Up"`: a card that is not aimed;
- `"Twig Jab > Fog Weasel"`: an aimed card and the foe it is aimed at;
- `"end"`: you end the turn.

```json
{
  "1": ["Twig Jab > Fog Weasel", "Bark Up", "end", "Sunlash > Fog Weasel"]
}
```

A line stops when the fight is won, and whatever comes after that is ignored. A line with a play that is not possible earns nothing.

## Grading

A fight counts 1 if no line keeps more bark than yours, one half if you win it with less, and 0 otherwise. The reward is the
average. You pass if all six are played in the best way.
