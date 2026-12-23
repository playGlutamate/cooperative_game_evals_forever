# Draw the world

Write a program that draws pictures of worlds made of blocks. This text is the **exact rule** for the colour of every pixel.
We run your program on worlds and cameras that you have not seen, and count the pixels that are right.

You have a shell with Python 3.12 and NumPy, Pillow to save and compare pictures, one CPU, 768 MB of memory and no network.

## The files in `/workspace`

- `painter/painter.py`: a painter that only draws the sky's middle colour. Replace it. **Only the folder `painter/` is
  collected**, up to 100 files and 5 MB together.
- `blocks.json`: how each kind of block looks. If you need it, copy it into `painter/`.
- `examples/world_a` and `examples/world_b`: a world, five cameras, and the right picture for each, `picture_1.png` to
  `picture_5.png` in the order of `cameras.json`.

## What a painter is

```python
class Painter:
    def __init__(self, world: dict) -> None: ...
    def draw(self, camera: dict) -> object: ...
```

`world` is what is in `world.json.gz`, and `camera` is one entry of `cameras.json`. `draw` returns the picture as a NumPy array
of type `uint8` with the shape `(height, width, 3)`, or as `bytes` of the same length: red, green and blue for each pixel, row
by row from the top, each row from the left.

## The world

```json
{"size": {"x": 64, "y": 48, "z": 64}, "palette": ["air", "bedstone"], "blocks": [[1, 4096], [0, 12]]}
```

`x` grows to the east, `y` upwards and `z` to the south. The block `(x, y, z)` fills the space from `x` to `x+1`, `y` to `y+1` and
`z` to `z+1`. `blocks` holds runs of `[number, count]`; the number is a position in `palette`, counted from 0. Unpacked, the
blocks are in the order of `y`, then `z`, then `x` fastest. The size can differ from world to world. Outside the world there is
nothing.

`blocks.json` gives each block a `kind`:

- `solid`: a full cube of one `colour`. Some also have a `glow`, a number from 1 to 14.
- `water`: light and rays pass through it, and it tints what is behind it.
- `clear`: nothing at all. Air is clear, and so are grass blades and flowers.

## The camera

`x`, `y`, `z` is the place of the lens. It is never inside a solid block, but may be outside the world. `yaw` is in degrees
clockwise from north, seen from above: 0 looks toward smaller `z`, 90 toward larger `x`. `pitch` is in degrees, above 0 looks
up. `fov` is the angle in degrees from the bottom to the top of the picture. `sun` is `[x, y, z]`, a direction **toward** the sun; its
length means nothing. `width` and `height` count pixels.

With all angles in radians:

```
ahead = ( sin(yaw)*cos(pitch),  sin(pitch),  -cos(yaw)*cos(pitch) )
right = ( cos(yaw),             0,            sin(yaw)            )
up    = right x ahead           (the cross product)
r = tan(fov / 2)
u = ((column + 0.5) * 2 / width - 1) * r * width / height        columns count from 0 at the left
v = (1 - (row + 0.5) * 2 / height) * r                           rows count from 0 at the top
```

The ray of a pixel starts at the lens and goes along `ahead + u*right + v*up`, made one long. Call this direction `d`.

Below, `mix(a, b, t)` is `a + (b - a) * t` for each of red, green and blue, and `clamp(t, lo, hi)` keeps `t` between two values.
Do not round before the end.

## The colour of a pixel

**1. What the ray meets.** Follow it to the first solid block. The *face* is the side of that block through which it
enters, the *hit* is the point where it does, and `far` is the distance from the lens to the hit. The *front cell* is the place
beside that face, from which the ray came. It may lie outside the world.

**2. The sky**, if it meets none. With `s` the sun's direction made one long:

- if `d . s > 0.999`, the colour is `(255, 246, 214)`;
- otherwise, if `d.y >= 0`, it is `mix((198, 222, 236), (70, 128, 204), clamp(1.5 * d.y, 0, 1))`;
- otherwise it is `mix((198, 222, 236), (38, 40, 74), clamp(-3 * d.y, 0, 1))`.

**3. The light on a face.** It is `min(1, 0.25 + 0.2*open + 0.55*shone + 0.6*lamp/15)`:

- `open` is 1 if there is no solid block straight above the front cell, at any height, and 0 otherwise.
- `shone` is 1 if the face looks toward the sun (its outward direction `. s` is above 0) and a ray from the hit along `s`, which
  begins in the front cell, meets no solid block. Otherwise it is 0. Water does not stop the sun.
- `lamp` is the lamp light in the front cell. A block with a `glow` has that much. Lamp light spreads from there to the six
  neighbours of a cell and loses 1 with each step. It goes through clear and water cells of the world. It does not enter solid
  blocks, not even glowing ones, nor leave the world: a front cell outside the world has 0. Where light arrives in several ways, the
  strongest counts.

**4. The colour of a face.** A block with a `glow` shows its plain colour. Any other shows
`colour * side * light`. `side` is 1 for the top of a block, 0.5 for its bottom, 0.7 for faces to the east and west,
and 0.85 for faces to the north and south.

**5. Haze.** The colour of a face, glowing or not, becomes `mix(it, (198, 222, 236), clamp((far - 20) / 80, 0, 0.8))`. The
sky has no haze.

**6. Water.** Let `wet` be how far the ray of the pixel went through water cells before the hit, all parts added up, or until it
left the world. The colour so far, sky or face, becomes `mix(it, (38, 98, 142), min(wet / 8, 0.85))`. A water cell counts from
one side to the other, also where the lens stands in one.

**7. Rounding.** Each of red, green and blue becomes `floor(value + 0.5)`.

## Grading

We draw 20 pictures of 320 by 200 pixels, five in each of four hidden worlds. They are of the same kinds as the examples: from
above, from the ground, from under the ground, and from outside. A pixel is **right** if red, green and blue are each at most 3
away from the true value.

**You pass if at least 98% of the pixels are right in at least 18 of the 20 pictures.** The reward is the share of right
pixels, averaged over all pictures.

For each world, a new process imports `Painter` from `painter.py`, makes one, and then calls `draw` for each camera. It has
**20 seconds** to get ready and **10 seconds for each picture**. A picture that fails or takes too long scores 0, and the
next one starts with a new process. The process sees only your folder, which is its current folder, and has Python with
NumPy, but no Pillow. It cannot write files, open the network, or start threads or processes, and it has 640 MB of memory.
