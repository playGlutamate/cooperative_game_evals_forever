# Where was this?

Somebody walked through a small world made of blocks and took twelve photos. For each photo, work out **where the
camera stood and which way it looked**. You have the whole world as data, a map, and the photos. You also have a
shell with Python, Pillow and NumPy, and `view_image` to look at pictures. Nobody will tell you how well you are
doing, so find your own way to test an answer before you trust it.

## The files in `/workspace`

- `photos/photo_01.jpg` to `photo_12.jpg`, 640 by 400 pixels each.
- `world.json.gz`: every block of the world.
- `map.png`: the world from above. Each square is the highest block of its column, brighter where the land is
  higher. The numbers along the top are `x` and those down the side are `z`.

## The world

It is 64 blocks wide, 48 high and 64 deep. `x` grows to the **east**, `z` grows to the **south** and `y` grows
upwards. The block `(x, y, z)` fills the space from `x` to `x+1`, `y` to `y+1` and `z` to `z+1`. Beyond the edges
there is nothing but sky.

`world.json.gz` is gzipped JSON:

```json
{"size": {"x": 64, "y": 48, "z": 64}, "palette": ["air", "bedstone", "..."], "blocks": [[1, 4096], [18, 12]]}
```

`blocks` holds runs of `[number, count]`. The number is a position in `palette`, counted from 0. Unpacked, the
blocks are in the order of `y`, then `z`, then `x` fastest, so block `(x, y, z)` is at `(y * 64 + z) * 64 + x`.

## The camera

- It stands in the middle of a column, at `(x + 0.5, z + 0.5)`, on the highest block of that column that is not
  part of a tree or a bush. It may stand under a tree.
- The lens is 1.6 blocks above the top of the block it stands on.
- It is level: it looks neither up nor down.
- It sees 55 degrees from the top to the bottom of the picture, and about 80 degrees from left to right.
- `facing` is counted in degrees clockwise from north, seen from above: 0 is north (towards smaller `z`), 90 east,
  180 south and 270 west. It can be any whole number from 0 to 359.

The photos were taken at different hours. The sun rises in the east, stands in the south at noon and sets in the west.
The moon is always opposite the sun.

| Photo | Hour | Photo | Hour | Photo | Hour |
|---|---|---|---|---|---|
| `photo_01` | 07:00 | `photo_05` | 02:30 | `photo_09` | 16:45 |
| `photo_02` | 13:30 | `photo_06` | 10:30 | `photo_10` | 15:30 |
| `photo_03` | 08:30 | `photo_07` | 11:30 | `photo_11` | 14:30 |
| `photo_04` | 09:30 | `photo_08` | 12:30 | `photo_12` | 21:30 |

## What a photo shows

The photos show the blocks of the file, with light, shadows and haze. A few things are only decoration and are not in
the file: clouds, stars, thin blades of grass, and leaves that stick out of the blocks they belong to. Leaves and
grass very close to the lens are partly see-through. Flowers are real blocks.

## What to deliver

Write `/workspace/answer.json`:

```json
{
  "photo_01": {"x": 10, "z": 52, "facing": 135},
  "photo_02": {"x": 31, "z": 8, "facing": 270}
}
```

`x` and `z` name the column on which the camera stands. The numbers above are made up.

## Grading

A photo is **found** if your column is at most 1.5 blocks away from the true one and `facing` is at most 10 degrees
off. **You pass if at least 10 of the 12 photos are found.**

The reward is the average over all twelve photos and gives credit for near misses. For each photo, the place is worth
1 up to 1.5 blocks away and falls evenly to 0 at 8 blocks. Half of that is kept whatever the direction; the other
half is kept in full up to 10 degrees off and falls evenly to 0 at 45 degrees. A photo left out scores 0, and a wrong
answer costs nothing.
