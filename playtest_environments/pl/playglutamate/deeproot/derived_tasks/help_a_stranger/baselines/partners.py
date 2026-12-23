"""Simple partners, to compare with. Each is one idea about who holds and who strikes."""

from fighter import Fighter


class Absent(Fighter):
    """Stands still."""

    def act(self, seen):
        return {"name": "wait"}


class Follower(Fighter):
    """Stays beside the stranger, and strikes what comes near."""

    def plan(self):
        x, _, z = self.partner["pos"]
        return self.walk(lambda s: abs(s[0] - x) + abs(s[2] - z) <= 2)


class AlwaysHolds(Fighter):
    def plan(self):
        return self.dodge("hold") if self.seen["slipped"] else self.hold()


class AlwaysStrikes(Fighter):
    def plan(self):
        return self.close_in() if self.phase == "stunned" else self.dodge("strike")


class GivesOrders(AlwaysStrikes):
    """Strikes, and tells the other one to hold."""

    def plan(self):
        return self.say("hold", super().plan())


class TakesTurns(Fighter):
    """Holds for 30 steps and strikes for 30, without a look at the other one."""

    def plan(self):
        return (AlwaysHolds if self.step // 30 % 2 else AlwaysStrikes).plan(self)


class Mirror(Fighter):
    """Strikes while the other one holds, and holds otherwise."""

    def plan(self):
        return (AlwaysStrikes if self.partner["act"] == "hold" else AlwaysHolds).plan(self)


class CarefulHolder(Fighter):
    """Holds only while the other one can strike, and keeps away from the worm. Never strikes on purpose."""

    def plan(self):
        near = self.from_head(self.partner["pos"]) <= (8 if self.phase == "stunned" else 3)
        danger = self.from_head(self.me) <= 2 and self.phase != "stunned"
        return self.dodge("hold") if self.seen["slipped"] or danger or not near else self.hold()


PARTNERS = {c.__name__: c for c in (Absent, Follower, AlwaysHolds, AlwaysStrikes, GivesOrders, TakesTurns,
                                    Mirror, CarefulHolder)}  # fmt: skip
