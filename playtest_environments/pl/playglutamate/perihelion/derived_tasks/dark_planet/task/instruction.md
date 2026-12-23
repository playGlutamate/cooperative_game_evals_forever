# The dark planet

Six comets were thrown into a small star system. None of them flew the way it should have. Something you cannot see is
circling the star and pulling on them.

Find it. Then use its gravity: choose one launch that threads all four rings.

You have a shell with Python, numpy and Pillow, and `view_image` to look at pictures. You cannot launch anything
yourself: your one answer is graded after you finish.

## Your files

- `/workspace/system.json`: where the comets start, the star, the visible planet, and the rings. `mass` already
  includes the gravitational constant.
- `/workspace/flights.json`: six recorded flights. Each has its launch `angle` and `power` and a `track` of
  `[seconds, x, y]`, ten times a second and rounded to 0.1 units, for at most 8 seconds. One ends early, because it hit
  the visible planet. The comets flew one at a time and did not affect each other.
- `/workspace/flights.png`: the same flights as a picture, 1280 pixels wide for 1600 units.

## The physics

- `x` grows to the right and `y` grows **downwards**. The picture covers `x` from 0 to 1600 and `y` from 0 to 900.
- A launch at `angle` degrees (0 is right, 90 is up) and `power` from 0 to 100 has the speed `v = 100 + 3 * power` in
  units per second, so it starts with `vx = v * cos(angle)` and `vy = -v * sin(angle)`.
- Each body pulls the comet towards its centre with the acceleration `mass / distance²`. The star and the visible
  planet do not move. Comets pull on nothing.
- The game computes flights in steps of 1/120 second with velocity Verlet (half a kick, a drift, half a kick).
- The dark planet moves at a constant speed on a circle around the centre of the star. At time `t` in seconds after
  **any** launch it is at

  ```
  x = star_x + orbit_radius * cos(phase + 360 * t / period)
  y = star_y - orbit_radius * sin(phase + 360 * t / period)
  ```

  with angles in degrees. A positive period runs anticlockwise on screen, a negative one clockwise.
- A flight ends when the comet's centre comes within the radius of the star or a planet, has threaded all four rings, is more than 500 units
  outside the picture, or has flown for 24 seconds. A ring is threaded when the comet's centre comes within the ring's
  radius of its centre. Any order counts.

## Your answer

Write `/workspace/solution.json`:

```json
{"orbit_radius": 0, "phase": 0, "period": 0, "mass": 0, "angle": 0, "power": 0}
```

The first four describe the dark planet. The last two are your launch, and are rounded to two decimals. Whole extra
turns in `angle` or `phase` do not matter, but `power` must be from 0 to 100 and `period` at least 0.1 seconds long in
either direction.

## Grading

You pass if both are true:

1. **You found it.** Over the first 12 seconds, your dark planet is never more than 15 units from the real one, and
   your mass is within 5%.
2. **You used it.** Your launch, flown once in the real system, threads all four rings.

Each is worth half of the reward.
