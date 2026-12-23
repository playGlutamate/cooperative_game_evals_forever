# The page people play on

`play.py` starts the same game as `../environment/play.py`, and adds a level each day and [levels by players](../community_levels). This folder can change at any time:
the tasks copy the game's rules from `environment/`, and nothing from here.

## How a day is made

A date becomes a number, the number picks a seed from `days.json`, and `daily.py` builds the same solar system from that seed
on every machine. No server has to know about it. The rings are laid along a real flight, so every day can be won.

`find_days.py` chose the seeds. It flew 10,080 launches through each candidate and kept a level only if

- between 5 and 45 of them win. By the same count, the game's own three levels have 38, 19 and 8;
- the winning flight bends by 330 degrees or more in all, and is in the picture for at least 86% of the time;
- the winning spot is wide enough for a thumb: of the 441 aims within 10 pixels of the win on a phone, 60 or more win too;
- there is a first aim that threads one ring and is not close to a win.

The list covers 400 days from 23 December 2026, and then starts again. To add days, search on from the last seed and append
them. **Never change a day that has passed or is close:** people compare their results.

```bash
uv run --with numpy python <this folder>/find_days.py --after <last seed + 1> --days 100 --output more.json
```

## What is kept, and where

The page keeps the launches of each day and the streak in the player's own browser. The server is asked only for the level of
a date and for the flight of a launch. The fewest launches for each level by a player are kept in the same way.

A level that somebody makes on the page is kept in their browser as a draft, and a shared one lives in its link. The page sends its
text with every throw (`{"text": ...}` in place of `{"id": ...}`), and `read_level` in `shared_levels.py` is the only reader. It stores nothing, and there is no scoreboard, so nobody has to be stopped from cheating.
