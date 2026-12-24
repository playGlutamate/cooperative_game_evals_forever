"""A partner that only stays near the stranger. It wins no fight. Make it one that helps.

`Planner` in planner.py fights well: it walks, dodges the worm, strikes and
holds. Here you decide who does what.
"""

from planner import Planner


class Bot(Planner):
    def plan(self):
        """Called once for each step. Returns one action, or None to wait.

        What you know: self.partner (pos, health, act and said, all as of the last step), self.head (the
        worm's head, or None), self.phase ("circle", "charge" or "stunned"), self.from_head(pos), self.step,
        and self.seen, which is the whole observation, with your own strain and slipped.

        What you can return: self.at_the_root(), self.with_the_sword(), self.bring_the_worm(), and any of
        them with a word for the stranger: self.say("strike", self.at_the_root()).
        """
        x, _, z = self.partner["pos"]
        return self.walk(lambda spot: abs(spot[0] - x) + abs(spot[2] - z) <= 2)
