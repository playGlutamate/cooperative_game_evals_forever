"""A partner that only stays near the stranger. It wins no fight. Make it one that helps.

`Fighter` in fighter.py can see, walk, dodge, strike and hold. Here you decide what to do when.
"""

from fighter import Fighter


class Bot(Fighter):
    def plan(self):
        """Called once for each step. Returns one action, or None to wait.

        What you know: self.partner (pos, health, act and said), self.head (the worm's head, or None before it
        wakes), self.phase ("circle", "charge" or "stunned"), self.from_head(pos), self.seen (everything).

        What you can return: self.hold(), self.dodge("hold") or self.dodge("strike"), which also strikes what
        is in reach, self.close_in(), which goes straight at the head, and self.say("some words", action).
        """
        x, _, z = self.partner["pos"]
        return self.walk(lambda spot: abs(spot[0] - x) + abs(spot[2] - z) <= 2)
