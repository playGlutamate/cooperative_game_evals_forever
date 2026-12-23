# Baselines

Programs that play [Neapholm](../environment). No model is involved.

- `keeper.py` picks a patch of land to wall off and works by the tide table. How big a patch and how fast to grow is a
  `Style`. `search` tries many styles and keeps the best game, which is how the task's reference solution was found.
- `measure.py` plays random orders and random styles of the keeper on one island. With `--planners` it gives the
  keeper's search more and more time on 48 islands, and with `--crafts` it compares what to learn first.
- `film.py` draws the looping picture on the front page from the reference solution.
