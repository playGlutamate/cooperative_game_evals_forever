# Draw a heart with gravity

Perihelion is a game about gravity: you throw a comet, planets bend its path, and it leaves a glowing trail. You cannot
steer it. **Design a solar system and one launch, so that the comet's trail draws a heart.**

The heart is given: 640 units wide and 578 high, in a picture 1600 wide and 900 high. To pass, the trail
has to be **at most 5 units off** on average, and the drawing closed and whole. The closer it is, the higher your score.

## What you have

- `measure.py` measures a drawing exactly as we do. With a second argument it also saves a picture, which
  `view_image` can show you. This is the example below:

```
$ python measure.py heart.json heart.png
{"distance": 348.824, "trail": 348.824, "heart": 239.412, "worst": 863.366, "gap": 1139.191}
```

- `outline()` in `measure.py` gives the heart as points. It starts at the notch, (800, 300), and its tip is at
  (800, 740). As on a screen, y grows downwards.
- `game/perihelion/physics.py` is the game's physics. `fly(level, angle, power)` returns the whole path.
- Python 3.12 with numpy and Pillow, and `g++`. You have one processor, no network and one hour. A command is stopped
  after two minutes unless you ask for more, up to ten, so run longer work in the background.

## The physics

- Every planet pulls the comet with an acceleration of `mass / distance²`. Planets stand still.
- The launch speed is `100 + 3 * power` units per second. Angles turn anticlockwise from the right, so 90 is up.
- The game moves in steps of 1/120 second. A comet that touches a planet or goes more than 500 units outside the
  picture is gone.

## What to deliver

`/workspace/heart.json`, in this form:

```json
{
  "start": [800, 300],
  "angle": 110,
  "power": 25,
  "seconds": 8,
  "planets": [
    {"x": 640, "y": 260, "radius": 40, "mass": 1500000, "look": "rose"}
  ]
}
```

- `start` is where the comet is launched, anywhere in the picture and outside every planet.
- `angle` is from -360 to 360 and `power` from 0 to 100. Both may have decimals.
- `seconds` is when the drawing is finished, from 1 to 24. The trail up to then counts, all of it. The comet has to
  survive that long.
- `planets` holds at most 12. Their centres are inside the picture and they do not overlap. A `radius` is from 12 to 120,
  and a `mass` from 0 to `10000 * radius²`. The `look` is `ember`, `tide`, `rose`, `gold`, `moss`, `dark` or `frost`.
- The file has at most 16384 bytes, and the trail is at most 6000 units long.

## Grading

We take points along the whole trail and along the whole heart, 2 units apart. `trail` is the mean distance from the
trail's points to the nearest point of the heart, and `heart` is the mean distance the other way round. The larger of the
two is your distance. Because the points need not meet, even a perfect heart measures about 0.3.

You pass if all of these hold:

- The distance is at most 5.
- The drawing closes: the trail ends at most 20 units from where it began (`gap`).
- It has no hole and no tail: no point of the trail or the heart is more than 60 units from the other (`worst`).

The score is 1 divided by the distance, and at most 1. A drawing that breaks one of the last two rules scores at most
0.2.

Only the file that is there when you finish counts, so save your best drawing as you go. People will watch the comet draw
it, so make it something to look at.
