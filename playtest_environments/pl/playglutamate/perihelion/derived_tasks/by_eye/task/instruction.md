Play Perihelion, a game about gravity. Throw a comet so that **one single flight** passes through every ring.

- `look()` shows the level. It is free.
- `launch(angle, power)` throws a comet and shows the whole flight as a glowing trail. Fainter trails are your last
  few launches.
- The angle is in degrees: 0 is right, 90 is up, 180 is left, 270 (or -90) is down. Power goes from 0 to 100. Both
  take up to two decimals.
- You cannot steer after launch. Planets pull the comet, more strongly the closer it gets. Heavier planets pull
  harder. A moon keeps moving along its orbit during the flight, and starts from the same place each time.
- A flight ends when it has threaded every ring, hits a planet or moon, drifts too far away, or after 24 seconds.
- Rings can be threaded in any order, but they do not carry over: every launch starts again from none.

There are three levels. The next one opens when you clear the one before. You have **40 launches in total** for all
three, and win by clearing the third. Going far outside the picture is allowed, if the comet comes back.

When you have won, or have no launches left, finish with a short playtest note to the designer: what was fun, what was
confusing, and how you found your aim.
