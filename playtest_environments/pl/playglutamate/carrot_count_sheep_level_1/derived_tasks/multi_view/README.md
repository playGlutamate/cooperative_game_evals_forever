# multi_view

Capability: `multi_view_3d_spatial_reasoning`. Level 1 is built as a 3D scene. The agent gets the full written
rules and ten partial pictures, and must deliver winning moves (`solution.txt`) and the level it worked out
(`map.txt`). It never touches the game.

The verifier replays the moves on the real level with its own copy of the engine. **Only a win passes.**
Reward is 0.8 for the win plus 0.2 times the share of correct map cells. The metrics also give
`terrain_accuracy` and `objects_found` (pen, carrot and the three sheep). `replay.json` holds the played moves.
The reference solution wins in 23 moves; the shortest win is 21.

## Pictures

```bash
uv run python <this folder>/render/render_views.py              # writes task/workspace/images/
uv run python <this folder>/render/render_views.py --coverage   # also prints the pixels each tile gets
uv run pytest <this folder>/tests
```

The same pixels come out on macOS and Linux (arm64, Pillow 13.0.0). The PNG bytes can differ between machines
because their zlib builds differ, so the test compares pixels.

`render/scene.py` reads the level file and the game's sprites and needs only Pillow. Sheep and carrot are the
original sprites given thickness, walls use the brick sprite and the pen uses its sign. The camera list is in
`render_views.py`. After changing it, update the table in `task/instruction.md` (a test compares the headings)
and raise the task version.

## Why the ten are enough

Columns and rows count from 0 at the north-west corner. A tile is placed by counting grid lines from a board
edge or from a tile that is already placed.

| Element | Pinned down by |
|---|---|
| North wall, all of row 0 | 10 (from its west end) and 5 (its east end) |
| South wall, all of row 7 | 8 and 9 |
| Water in row 6 | 8 and 9 |
| Water in column 0 | 6, from the corner at the south wall |
| Water in column 7 | 5, from the corner at the north wall |
| Water at the west end of row 1 (columns 0 to 2) | 1 and 10 |
| Sheep 1 at column 2, row 3 | 6 (number and place), 1 |
| Sheep 2 at column 5, row 2 | 5 (number and place), 3; 10 gives the place only |
| Sheep 3 at column 3, row 4 | 3 and 7 (number, west of the sign), 6 |
| Pen at column 4, row 4 | 5 (counting from the east edge), 7 and 9 |
| Carrot at column 2, row 5 | 6 and 8 |

No picture is enough alone: none shows more than 40 of the 64 tiles, and none shows all three numbers readably.
Pictures 8, 9 and 10 show no number at all, 7 shows no edge of the board, and 1 and 10 do not show the pen.
The tests check the tile and number limits from what each camera really sees, and that all ten together show
every tile and every number.
