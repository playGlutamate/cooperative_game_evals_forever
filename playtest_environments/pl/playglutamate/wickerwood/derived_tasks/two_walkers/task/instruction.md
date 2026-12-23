# Two walkers

You are **player {{player}}** in a team of two. Player 1 is the **Lookout**, player 2 is the **Keeper**. Together you walk
through six fights, with two foes in each. You win or lose together: you share one body, with 32 bark, and when the bark is
gone the run is over. Every foe that you fell counts, and you pass if you win all six fights.

Each of you knows something that the other needs. You cannot see each other's screens or thoughts. All you have is a few short
messages.

| | The Lookout | The Keeper |
|---|---|---|
| Sees alone | How hard each foe is about to strike | The season |
| Holds | Twigs, which hit foes | Wards, which stop blows |

Both see the foes, their bark and the team's bark. Nobody sees the other's hand.

## A round

1. The season and every foe's blow are rolled anew. They do not depend on the round before.
2. The Lookout calls `speak` to tell the Keeper something, or an empty text.
3. The Keeper calls `play` to put up to 2 wards in front of foes, and can send the Lookout a message with it.
4. The Lookout calls `play` to use up to 2 twigs on foes.
5. Each foe that still stands strikes. A foe that has just fallen does not. A ward takes its number off the blow of **the foe it
   stands in front of**, and only in this round. What is left comes off your bark.
6. You both draw back up to 4 cards. Cards that you did not play stay in your hand, so you can save a good one.

**Twigs** have a season and a number. A twig hits for its number, and for **three times** its number in its own season. There are
12: a 3, a 4 and a 5 for each of spring, summer, autumn and winter.

**Wards** are 4, 4, 6, 6, 8, 8, 10, 10, 12 and 12. Two in front of the same foe add up.

When all your cards have been drawn, the ones that are not in your hand are shuffled and drawn again. Your bark does not come
back between fights. After 60 rounds the run is lost.

| Foe | Bark | It strikes for one of these, each as likely as the others |
|---|---|---|
| Ember Vole | 16 | 0, 5, 9 |
| Bogling | 24 | 0, 6, 12 |
| Gloomcap | 28 | 0, 0, 16 |
| Fog Weasel | 32 | 4, 8, 14 |
| Bramble Hog | 38 | 0, 9, 15 |
| Hollow Stag | 50 | 0, 10, 20 |

## Talking

**Each of you has 150 characters for the whole run**, spaces included, and at most 40 in one message. A run takes about 25 to 30
rounds, so that is five or six characters for each round. When yours are used up, you can say nothing more. You have not agreed on
anything beforehand, and the other player has read this same text.

Nothing else reaches the other player: not your thoughts, and not your last message at the end.

## Your tools

`look` waits until it is your turn, and shows what you know. **Call it first.** After `speak` and `play` you get the next view by
itself, as soon as it is your turn again. Go on until you read that the run is over. If you stop earlier, the other must go on
alone, and nobody can win alone.
