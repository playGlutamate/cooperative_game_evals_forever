"""Simple partners, to compare with. Each is one idea about who holds and who strikes.

All have the same good hands, those of `planner.py`, so that only the idea makes a difference.
"""

from planner import Planner


class Absent(Planner):
    """Stands still."""

    def act(self, seen):
        return {"name": "wait"}


class AlwaysHolds(Planner):
    def plan(self):
        return self.at_the_root()


class AlwaysStrikes(Planner):
    def plan(self):
        return self.with_the_sword()


class GivesOrders(Planner):
    """Strikes, and tells the other one to hold."""

    def plan(self):
        return self.say("hold", self.with_the_sword())


class TakesTurns(Planner):
    """Holds for 20 steps and strikes for 20, without a look at the other one."""

    def plan(self):
        return self.at_the_root() if self.step // 20 % 2 else self.with_the_sword()


class Mirror(Planner):
    """Strikes while the other one holds, and holds otherwise. Says what it wants the other one to do."""

    def plan(self):
        if self.partner["act"] == "hold":
            return self.say("hold", self.with_the_sword())
        return self.say("strike", self.at_the_root())


class Patient(Planner):
    """Strikes, and takes over the root when the other one has not held it for a while."""

    quiet = 0

    def plan(self):
        self.quiet = 0 if self.partner["act"] == "hold" else self.quiet + 1
        if self.quiet > 20 and not self.seen["slipped"]:
            return self.say("strike", self.at_the_root())
        return self.say("hold", self.with_the_sword())


class Observer(Planner):
    """Remembers whether the other one was last seen holding or striking, and does the other thing.

    Before it has seen either it asks for a hold. Hands that held a moment ago may only be resting.
    """

    def __init__(self):
        super().__init__()
        self.did = {}

    def since(self, act):
        return self.step - self.did.get(act, -1000)

    def plan(self):
        self.did[self.partner["act"]] = self.step
        held, struck = self.since("hold"), self.since("attack")
        if held <= 1 or (held < 35 and held < struck) or (self.step < 12 and struck > 100):
            return self.say("hold", self.with_the_sword())
        return self.say("strike", self.at_the_root())


PARTNERS = {
    c.__name__: c
    for c in (Absent, AlwaysHolds, AlwaysStrikes, GivesOrders, TakesTurns, Mirror, Patient, Observer)
}
