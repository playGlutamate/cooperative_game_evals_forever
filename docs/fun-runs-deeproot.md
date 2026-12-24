# Is Deeproot fun? Twelve runs, one change

On 24 December 2026 we tried [the whole circle](is-it-fun.md) on [Deeproot](../playtest_environments/pl/playglutamate/deeproot/environment/README.md):
six players, a judge, a feedback agent, one change to the game, and six players again.

**What a model says about itself is not a measure of fun.** Six runs on a side are few, and all of them are in one world. Every
difference below can be chance.

## In short

- Before the change, 4 of 6 players made the stone pick that was their goal. After it, 6 of 6 did.
- They were **not faster**. The pick came at action 15, 22, 24 and 29 before, and at 13, 20, 23, 33, 37 and 37 after.
- The sick ground at the start, "blight", no longer passes for stone: 12 moments of the first six runs come from that mix-up, and
  none of the later six.
- Players were about as often confused as before (18 moments, then 17). Where stone lies is still not clear to them.

## The setup

Each player saw the 3D page and had its goal in one sentence: "Craft a stone pick. On the way you need wood, planks, a workbench, a
wood pick and some stone." At most 60 actions, 15 minutes, and 1 dollar (Haiku) or 5 dollars (Opus), with a question about the
game's taste every 8 actions. The time limit is three times that of `--length short`, because our machine was busy; nobody needed
more than 5 minutes. The world is number 7 in all twelve, so the differences are between players and not between worlds.
`claude-opus-5-6` judged every run and wrote the feedback. No player knew of the others.

## Before the change

| Run | Player | Stone pick | How it ended | Actions | Minutes | Dollars |
|---|---|---|---|---|---|---|
| haiku-s7 | claude-haiku-5-5 | action 22 | says it won | 22 | 2.5 | 0.02 |
| haiku-2 | claude-haiku-5-5 | never | says it ran out of actions, but it had 27 left | 33 | 3.6 | 0.02 |
| haiku-3 | claude-haiku-5-5 | never | gave up | 25 | 2.2 | 0.02 |
| haiku-4 | claude-haiku-5-5 | action 24 | says it won | 24 | 2.4 | 0.02 |
| haiku-5 | claude-haiku-5-5 | action 29 | says it won | 29 | 2.6 | 0.02 |
| opus-1 | claude-opus-5-6 | action 15 | says it won | 15 | 1.9 | 0.32 |

"Says it won" is the player's word for having reached its goal. That the pick was made, we read from the game.

What the judge found, 82 moments in all:

| Run | Pleasant | Either way | Unpleasant |
|---|---|---|---|
| haiku-s7 | 2 curiosity, 2 satisfaction | 2 surprise | 2 confusion, 1 frustration, 1 boredom |
| haiku-2 | 4 curiosity, 2 satisfaction | 1 surprise | 6 confusion, 4 frustration, 1 boredom, 1 disappointment |
| haiku-3 | 1 curiosity, 1 satisfaction | 1 tension | 5 confusion, 2 frustration |
| haiku-4 | 3 curiosity, 2 satisfaction, 1 joy | 1 surprise | 2 frustration, 1 confusion |
| haiku-5 | 3 curiosity, 2 satisfaction, 1 impressed | 1 surprise | 4 frustration, 2 confusion, 1 boredom |
| opus-1 | 6 impressed, 3 curiosity, 3 satisfaction | 1 surprise, 1 tension | 2 confusion, 1 frustration, 1 boredom, 1 disappointment |

### In their words

> It looked like cobblestone, but it was "blight" and dropped dirt. That fooled me.
>
> opus-1, action 8, surprise

> So the dark tiles are blight, not stone, and nothing told me what stone looks like.
>
> haiku-4, action 13, confusion

> I'm not finding much value in more tries, so I'll wrap up as stuck
>
> haiku-3, action 25, frustration

> crafting the second workbench in the pit and then the stone pick was the best moment, because I solved it myself
>
> haiku-s7, action 22, satisfaction

> "Root cannot be mined" made sense at once because I could see the root.
>
> opus-1, action 11, impressed

## What the feedback agent proposed

It read all six runs and the game's code, and named four changes, most useful first:

1. **Paint blight as sick soil, not as grey cobblestone** (`web/src/art.js`). This one was built.
2. Say how deep stone lies, as soon as the wood pick is made and all the way down (`web/src/hints.js`). Open.
3. When the needed workbench is still in the bag, say to put it down (`deeproot/engine.py`). Open.
4. Do not cover the workbench milestone with "Placing workbench" (`web/src/live.js`). Open.

It also set complaints aside that were not the game's fault. The mark that says "4 blocks away" while the player stands at it, for
example, is a sentence of our playtest tools.

Six minutes before the proposal, the agent that looks after Deeproot had seen the same fault in the players' words and had drafted a
repair of its own. That draft was not used. What was built is the proposal as it was written: one painter and its comment. No rule,
message or hint changed.

## After the change

| Run | Player | Stone pick | How it ended | Actions | Minutes | Dollars |
|---|---|---|---|---|---|---|
| haiku-after-1 | claude-haiku-5-5 | action 37 | says it won | 37 | 4.5 | 0.02 |
| haiku-after-2 | claude-haiku-5-5 | action 37 | says it won | 37 | 4.4 | 0.02 |
| haiku-after-3 | claude-haiku-5-5 | action 23 | says it won | 23 | 3.2 | 0.02 |
| haiku-after-4 | claude-haiku-5-5 | action 33 | says it won | 33 | 4.1 | 0.02 |
| haiku-after-5 | claude-haiku-5-5 | action 20 | says it won | 20 | 2.9 | 0.01 |
| opus-after-1 | claude-opus-5-6 | action 13 | says it won | 13 | 2.0 | 0.29 |

We wrote down the first four lines of this table as our questions before the later runs began:

| | Before | After |
|---|---|---|
| Players that made the stone pick | 4 of 6 | 6 of 6 |
| Action of the first stone | 10, 17, 20, 21, never, never | 11, 16, 19, 22, 25, 29 |
| Blocks of blight dug | 27, by 6 of 6 players | 4, by 2 of 6 |
| Moments that take the ground for stone | 12, in 6 of 6 runs | 0 |
| Moments of confusion, frustration, boredom | 18, 14, 4 | 17, 12, 7 |
| Moments of satisfaction, curiosity, joy, impressed | 12, 16, 1, 7 | 21, 17, 5, 4 |
| All moments | 82 | 88 |

Which moments take the ground for stone is our own reading of the judge's list. The other numbers are counted.

The judge's marks for the eight criteria, from 0 to 1, as the mean of six runs:

| | Before | After |
|---|---|---|
| Clear goal | 0.51 | 0.53 |
| Feeling of control | 0.49 | 0.58 |
| Answers to actions | 0.56 | 0.57 |
| Fair challenge | 0.36 | 0.38 |
| Curiosity | 0.44 | 0.44 |
| Variety and pace | 0.44 | 0.44 |
| Delight and surprise | 0.51 | 0.56 |
| Wish to go on | 0.40 | 0.59 (five runs, one did not show it) |

"Wish to go on" rose the most. Its two lowest marks before, 0.1 and 0.15, belong to the two players that never got their pick.

### In their words

> Lovely picture: a pink-veined sick ground, a tiny sapling by my feet.
>
> opus-after-1, action 1, impressed

> Nothing on screen so far looks like stone, just purple ground and trees, so I'm now guessing about the stone step.
>
> haiku-after-4, action 17, confusion

> The banner keeps sending me to trees while I still need stone
>
> haiku-after-1, action 23, frustration

> The best moment was digging down into the hole and seeing the wall change from dirt to stone.
>
> haiku-after-4, action 33, joy

## What we take from it

The false trail is gone, and the question behind it is still there: where is the stone? It lies under the top three blocks of
that very ground, so digging the blight was not even wrong, only too shallow. A player who no longer digs there has to find the way down by itself. That
is what proposal 2 is about, and we have not tried it.

## All that was run, and what it cost

- **Two more runs were stopped early**, haiku-s1 after 13 actions and opus-s5 after 11. We had begun with a different world for each
  player and then decided on one world for all. That was the only reason, and nobody had judged them. They are not in the tables.
- No other run was made with these settings, repeated or left out. While the game was being connected, there were trials of the tools, some of them on
  Deeproot. They are not counted here either.
- Play cost 0.41 dollars before and 0.39 after, the judge 1.39 and 1.45, and the feedback 1.40: about 5.05 dollars for all, at the
  API's prices. For the stopped opus-s5 the cost is not known.
- The machine drew the 3D picture without a graphics card, and other work ran beside it. The minutes say more about that than about
  the game.
