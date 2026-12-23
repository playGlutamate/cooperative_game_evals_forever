# Predict the board

A carrot pushes numbered sheep around small boards. You get ten boards, each with a list of moves. Work out what each
board looks like after all of its moves. You cannot play the game here. You have a shell with Python, so you may do it by
hand or write a program.

The questions get harder. **Each one counts by itself**, so answer the ones you can.

## The board

A board is a list of rows, the top row first. Each character is one tile:

| Character | Tile |
|---|---|
| `#` | wall |
| `~` | water |
| `.` | empty grass |
| `P` | the pen |
| `@` | the carrot |
| `1` to `9` | a sheep with that number |

## The rules

The moves are `U` (up), `D` (down), `L` (left) and `R` (right). The carrot moves one tile at a time. "Solid" means wall or
water. Every board has solid tiles all around it.

1. **Walking.** If the next tile is empty grass, the carrot moves onto it. If it is solid, nothing happens.
2. **Pushing.** If the next tile holds a sheep, the carrot pushes it. Take the unbroken line of sheep that starts there and
   runs in the direction of the move, and look at the tile just past the last sheep in the line:
   - **Empty grass:** every sheep in the line moves one tile, and the carrot steps forward.
   - **Solid, with one sheep in the line:** nothing happens. The carrot stays where it is.
   - **Solid, with two or more sheep in the line:** the last two sheep merge. The last sheep stays where it is, and its
     number becomes the sum of the two. Any other sheep in the line move one tile, and the carrot steps forward.
   - **The pen:** the last sheep goes into the pen (rule 3), the others move one tile, and the carrot steps forward.
3. **The pen counts down.** On every board it takes a sheep numbered 3 first, then a 2, then a 1. The right sheep
   disappears, and the pen then wants the next number. If any other sheep goes in, the game is lost. That sheep then
   stands on the pen, so its number is drawn there.
4. **Winning.** When 3, 2 and 1 are all in, the carrot can walk into the pen, and that wins. The carrot is then drawn on the
   pen. Before that, trying to walk into the pen does nothing.
5. **After a win or a loss, nothing moves any more.** The remaining moves do nothing.

## An example

Start, with the moves `RDR`:

```
#######
#@2.3.#
#.....#
#######
```

`R` pushes the 2 and the carrot steps forward. `D` walks down. `R` walks right. The answer is:

```
#######
#..23.#
#..@..#
#######
```

## What to deliver

The questions are in `/workspace/questions.json`: a list of objects with `id`, `moves` and `board`.

Write `/workspace/answers.json`: one object with the `id` of each question and the final board, in the same form as the
starting board. For the example, if its id were `0`:

```json
{
  "0": ["#######", "#..23.#", "#..@..#", "#######"]
}
```

## Grading

A question is right if every tile of the board is right. The reward is the share of questions that are right, and **you pass
if all ten are**. A missing answer only costs you that question.
