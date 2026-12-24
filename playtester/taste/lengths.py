"""How long a playtest is: `short` for up to 5 minutes of play, `long` for up to 30.

What the player goes for in that time is the game's own business: `[goals]` in playtester.toml.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Length:
    name: str
    minutes: float
    actions: int
    max_cost: float  # dollars at most for the player, and then for the two steps behind it
    judge_cost: float
    improve_cost: float
    reflect_every: int  # actions between two reflections


SHORT = Length(
    "short", minutes=5, actions=60, max_cost=1.0, judge_cost=1.0, improve_cost=2.0, reflect_every=8
)
LONG = Length(
    "long", minutes=30, actions=300, max_cost=4.0, judge_cost=1.5, improve_cost=2.0, reflect_every=15
)
LENGTHS = {length.name: length for length in (SHORT, LONG)}

# For a game whose [goals] nobody has written yet.
ANY_GOAL = {
    "short": "Find out by yourself what this game wants from you, and reach the first thing it rewards.",
    "long": "Find out by yourself what this game wants from you, and get as far as you can.",
}


def go_on(length: Length) -> str:
    """Said behind every goal. Else players went home after a loss or two, with most of their time left."""
    return (
        f" This session is meant to last about {length.minutes:g} minutes. If you lose, try again. "
        "When you have reached the goal, go on with whatever interests you most. "
        "If you would rather stop, that is worth knowing: say so in a note, with the reason, "
        "and then play on until your time or your actions are up."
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
