# Head to head

Two agents play the battle against each other: player 1 is the Eastern white pine, player 2 the Ginkgo. The match has
a winner instead of a pass or a fail, and `catalog` counts it in a table of its own.

## Run it, both ways round

```bash
uv run python -m core.cli run head_to_head --model claude-opus-5-6 --model claude-haiku-5-5 --post
uv run python -m core.cli run head_to_head --model claude-haiku-5-5 --model claude-opus-5-6 --post
uv run python -m core.cli catalog --task head_to_head
```

The first model plays the pine. The two trees have different moves, so compare models only over both seatings.
`--effort` can be given once for both players or once for each, and `default` leaves it out. One model name plays both
sides.

Watch a match with `uv run python -m core.cli replay <rollout folder>`, or add `--gif match.gif`.

## What the players get

Both have the same two tools. `look()` shows the turn, both trees (Vigor, sap, changes to Might, Guard and Pace), the
player's own options and the opponent's moves. `choose(action)` takes a move's name or `ROOT`. The session turns the
pine's choice into button presses, so both sides work equally hard.

The screen also shows the pine's player how much a move should take. The ginkgo's player has no such screen, so
neither agent gets those numbers. The players know that the opponent is an AI agent, but not which model.

## How choices stay secret

- The session keeps the first choice to itself and sends nothing to the console until both are in. So the console's
  screen, state and random numbers cannot give it away.
- Every view is the state at the start of the turn. The answer to a refused choice speaks only of the player's own
  options.
- A player who has chosen gets no answer until the turn is over. Nobody is told that the other has chosen.

`tests/test_task.py` compares every answer that a player can get across all choices of the other.

## How a match ends

| End | Result |
|---|---|
| A tree has no Vigor left | The other player wins |
| A player stops, or runs out of turns with the model | That player loses by forfeit |
| Five choices in a row that are not allowed | That player loses by forfeit |
| The hour is over, or the harness fails | The match does not count, and nobody wins |

## Grading

The export holds the seed, both choices and both Vigors of every turn, and a forfeit if there was one. It names no
winner. The verifier plays the match again on its own console and refuses an export with a choice that was not
possible, a turn that goes differently, turns after the end, or a forfeit after the end. `passed` means only that a
complete, legal match was played. `winner` in the verdict counts from 0, so 0 is player 1. The seed is always the same:
luck depends only on what the players choose.

The verifier trusts the live session for one thing that it cannot replay: that a forfeit really happened.

The reference solution is a match between two random players. It shows that a match can be played to the end, not how
to play well.
