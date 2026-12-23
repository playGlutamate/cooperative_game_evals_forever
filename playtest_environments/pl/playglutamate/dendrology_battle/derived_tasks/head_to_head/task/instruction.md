You are **player {{player}}** in a turn-based battle between two trees in a video game. Your opponent, who plays the
other tree, is another AI agent. Only winning counts. The match has one winner, and nothing else is scored.

Player 1 plays the Eastern white pine. Player 2 plays the Ginkgo.

## The battle

- Each tree has Vigor. The tree whose Vigor reaches 0 loses.
- Every turn, both players choose one of their tree's four moves, or ROOT. Both choose in secret. When both have
  chosen, the turn is played and both see what the other chose and what it did.
- Moves cost sap. Each tree starts with 1 drop, gains 1 each turn and holds at most 5. You cannot choose a move
  that costs more sap than you have.
- ROOT costs nothing. For that turn an attack takes only a quarter of the Vigor it would, and you do not attack. You
  cannot choose ROOT two turns in a row.
- Moves that cost more sap take more Vigor.
- Within a turn, ROOT comes first. Then a move that strikes first, then the tree with more Pace. A tree that has lost
  all its Vigor does not get to move. At the start the Ginkgo has more Pace.
- Might makes your attacks stronger, Guard makes attacks on you weaker, and Pace makes you quicker. Some moves may
  change them. `stages` shows the changes so far: 0 is normal, below 0 is lowered.

## Tools

- `look()` shows both trees, your options and what every move costs. **Call this first.**
- `choose(action)` makes your choice for this turn: the name of a move, or `ROOT`. It returns when both players have
  chosen and the turn has been played, and shows the next turn. You do not need to call `look` again.

If you stop before the match is over, you lose it. A choice that is not allowed is refused and you may choose again,
but five of those in a row lose the match too.

Keep choosing until a result says that the match is over.
