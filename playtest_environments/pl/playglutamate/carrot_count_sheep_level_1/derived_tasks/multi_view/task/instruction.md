# Solve the level from ten pictures

`/workspace/images/` holds ten pictures of one small puzzle level, built as a 3D scene. Each picture shows only
part of it. Work out the whole level from them, then write down moves that win it. You cannot play the level:
your files are graded after you finish. You have a shell with Python and Pillow, and `view_image` to look at
pictures, so you may crop and enlarge them or write your own simulator.

## The board

The board is a grid **8 tiles wide (west to east) and 8 tiles tall (north to south)**. Outside it there is
nothing, drawn as plain beige. Thin lines separate the tiles, and grass and water each alternate between two
slightly different shades, like a chessboard. Each tile is exactly one of these:

- **Wall**: a cube of pale green bricks, one tile high.
- **Water**: blue, slightly lower than the grass.
- **Grass**: green. A sheep or the carrot can stand on it.
- **The pen**: a grass tile with "PUT # HERE" written flat on the ground. There is one pen.

On the grass stand:

- **The carrot**: you. It is drawn as a small, rounded, blue and purple creature with feelers. There is one.
- **Sheep**: white, each with a number. The number is on its north side and its south side, so from due east or
  west you cannot read it. No sheep has the same number as another.

Every sheep, and the carrot, stands in the middle of its tile with a round shadow under it, and faces east.
They are flat drawings given thickness, so from the east or west they look like plain striped blocks: mostly
white for a sheep, blue and purple for the carrot.
Their positions in the pictures are the starting positions. Nothing moves between pictures.

## The pictures

The dial in the top left corner is a compass seen from above: straight up on the dial is the way the camera
looks, and the red needle points north. All cameras also look somewhat downwards.

| Picture | Camera looks | Camera stands |
|---|---|---|
| `view_01.png` | north-north-east | low, inside the board near its west side |
| `view_02.png` | west | low, inside the board near its east side |
| `view_03.png` | south-west | low, inside the board near its north-east corner |
| `view_04.png` | south-east | low, inside the board near its north-west corner |
| `view_05.png` | north-north-east | above and beyond the south side |
| `view_06.png` | south-south-west | above and beyond the north side |
| `view_07.png` | north | above the board, looking steeply down at the middle |
| `view_08.png` | east-south-east | above and beyond the west side |
| `view_09.png` | west-south-west | above and beyond the east side |
| `view_10.png` | west-north-west | above and beyond the east side |

## The rules

The carrot moves one tile at a time: up (north), down (south), left (west) or right (east). Undo is not
available. "Solid" means wall, water or the edge of the board.

1. **Walking.** The carrot moves onto the next tile if it is free grass. If that tile is solid, nothing happens.
2. **Pushing.** If the next tile holds a sheep, the carrot pushes. Take the unbroken line of sheep that starts
   there and runs in the direction of the move, and look at the tile just past the last sheep in the line:
   - **Free grass:** every sheep in the line moves one tile, and the carrot steps forward.
   - **Solid, with one sheep in the line:** nothing happens.
   - **Solid, with two or more sheep in the line:** the last two sheep merge. The last sheep stays where it is
     and its number becomes the sum of the two. Any other sheep in the line move one tile, and the carrot steps
     forward. Merging cannot be undone.
   - **The pen:** the last sheep goes into the pen (see rule 3), the others move one tile, and the carrot
     steps forward.
3. **The pen counts down.** It takes a sheep numbered 3 first, then a 2, then a 1. The right sheep disappears
   into the pen, and the pen then wants the next number. If any other sheep goes in, you lose at once.
4. **Winning.** When 3, 2 and 1 are all in, the carrot must walk into the pen itself. That wins the level.
   Before then the carrot cannot enter the pen, and trying to does nothing.

## What to deliver

**`/workspace/solution.txt`**: your moves in order, as the letters `U`, `D`, `L` and `R`. Spaces and line breaks
are ignored. Use at most 500 moves. Moves that do nothing are allowed but count towards the limit. Moves after
the win are ignored.

**`/workspace/map.txt`**: the starting level as you worked it out. Write 8 lines of 8 characters, with the north
row first and west on the left:

| Character | Tile |
|---|---|
| `#` | wall |
| `~` | water |
| `.` | empty grass |
| `P` | the pen |
| `@` | the carrot |
| `1` to `9` | the sheep with that number |

For example, a different and smaller level could look like this:

```
####
#@2~
#.P~
####
```

## Grading

Your moves are played from the start on the real level. **You pass only if they win.** The map does not affect
passing. The reward is 0.8 for winning plus 0.2 times the share of map cells that are exactly right. A missing
or unreadable file scores nothing for its part.
