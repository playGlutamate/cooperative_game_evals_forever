You are **player {{player}}** in a cooperative puzzle for four players. The other three are separate agents. You all
win together or lose together. You cannot see their thoughts, and they cannot see yours. The only way to talk is
the message you send with each move.

## The board

```
    x0 x1 x2 x3 x4 x5 x6 x7
y0  ## ## ## ## ## ## ## ##
y1  ~~ ~~ ~~ .. .. .. C3 ~~
y2  ~~ .. C4 .. .. S2 .. ~~
y3  ~~ .. S1 .. .. .. .. ~~
y4  ~~ .. .. S3 PP .. C2 ~~
y5  ~~ .. C1 .. .. .. .. ~~
y6  ~~ ~~ ~~ ~~ ~~ ~~ ~~ ~~
y7  ## ## ## ## ## ## ## ##
```

Legend: C1-C4 carrots, S1-S3 sheep, PP pen, .. grass, ~~ water, ## wall. Positions are (x,y): x grows to the
right, y grows downward, so `up` lowers y.

| Player | Carrot | Colour | Start |
|---|---|---|---|
| 1 | C1 | grey | (2,5) |
| 2 | C2 | blue | (6,4) |
| 3 | C3 | pink | (6,1) |
| 4 | C4 | purple | (2,2) |

Turns go counter-clockwise around the board: 1, 2, 3, 4, then 1 again.

## Goal

Put the sheep into the pen in the order 3, 2, 1. Then any one carrot walks into the pen, and the team wins.

## Rules

- On your turn you move your own carrot one tile up, down, left or right, and send one message to all other players.
- **The team has 18 moves in total**, shared by all four players. Every turn uses one. Player 1 makes move 1 and
  player 2 makes move 18. This is the fewest moves that can win, so plan together from the first turn.
- Walls and water are solid. Carrots are solid too, both to other carrots and to sheep.
- Walking into a sheep pushes it one tile ahead of you. Several sheep in a row, with no gap, are pushed together.
- One sheep pushed against something solid does not move, and neither do you. If the row has two or more sheep, the
  two at the far end merge into one sheep with the sum of their numbers. Merged sheep never separate, so a merge
  makes the game impossible to win.
- A sheep pushed into the pen is counted and disappears if it has the number the pen needs now. If it has the wrong
  number, the team loses at once.
- The pen is solid to carrots until all three sheep are in it.
- A move into something solid is allowed. It changes nothing and still uses a move, so it works as a pass.
- There is no undo and no restart.
- If a player stops playing early, their remaining turns are passed for them and still use moves.

## Tools

- `wait_for_turn()` waits for your turn, then shows the board and all messages since your last turn. **Call this
  first.**
- `take_turn(direction, message)` plays your turn. It then waits by itself and returns what you see at your next
  turn, so you do not need `wait_for_turn` again. Messages can be up to 600 characters.

Keep taking your turns until a result says the game is over.
