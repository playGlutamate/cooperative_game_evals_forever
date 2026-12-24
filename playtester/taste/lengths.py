"""How long a playtest is: `short` for about 5 minutes of play, `long` for about 30.

What the player goes for in that time is the game's own business: `[goals]` in playtester.toml.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Length:
    name: str
    minutes: float
    actions: int
    max_cost: float  # dollars for the player alone. The judge and the feedback come on top
    reflect_every: int  # actions between two reflections


SHORT = Length("short", minutes=5, actions=60, max_cost=1.0, reflect_every=8)
LONG = Length("long", minutes=30, actions=300, max_cost=5.0, reflect_every=15)
# Dollars at most for the two steps behind the player.
JUDGE_COST, IMPROVE_COST = 2.0, 3.0
LENGTHS = {length.name: length for length in (SHORT, LONG)}

# For a game whose [goals] nobody has written yet.
ANY_GOAL = {
    "short": "Find out by yourself what this game wants from you, and reach the first thing it rewards.",
    "long": "Find out by yourself what this game wants from you, and get as far as you can.",
}

# Said behind every goal. Without it, players went home after their first loss, or with most of the time left.
GO_ON = (
    " If you lose, try again: there is time for several tries. When you have reached it, go on for as long "
    "as something in the game makes you curious."
)

# `playtester init` puts this at the end of a new playtester.toml.
GOALS = """
[goals]
# What the player goes for, in one sentence that says when it is reached. The controls and the way there are
# for the player to find out.
# A new player can reach `short` in about 5 minutes, or 60 actions, and `long` in about 30, or 300 actions.
short = ""
long = ""
"""
