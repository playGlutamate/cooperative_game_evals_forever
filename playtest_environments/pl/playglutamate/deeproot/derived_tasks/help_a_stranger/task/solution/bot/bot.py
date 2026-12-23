"""A partner that looks at what the other one does, and does what is missing."""

from fighter import Fighter

LONG_AGO = 10**6
REST = 62  # whoever held within so many steps may only be resting their hands


class Bot(Fighter):
    def __init__(self):
        super().__init__()
        self.did = {}  # the last step in which the partner was seen holding or striking

    def since(self, act):
        return self.step - self.did.get(act, -LONG_AGO)

    def plan(self):
        self.did[self.partner["act"]] = self.step
        if not self.head:
            return self.walk_to_root()
        if self.since("hold") <= 1 or self.seen["slipped"]:
            return self.say("hold", self.use_the_sword())
        if self.since("hold") <= REST and self.since("hold") < self.since("attack"):
            return self.say("hold", self.use_the_sword())
        return self.say("strike", self.open_the_shell())

    def walk_to_root(self):
        action = self.hold()
        return None if action == {"name": "hold"} else action

    def use_the_sword(self):
        return self.close_in() if self.phase == "stunned" else self.dodge("strike")

    def open_the_shell(self):
        """Hands last for 30 steps, so it holds only while the partner can strike."""
        stunned = self.phase == "stunned"
        if self.from_head(self.me) <= 2 and not stunned:
            return self.dodge("hold")
        action = self.hold()
        if action != {"name": "hold"}:
            return action
        theirs = self.from_head(self.partner["pos"])
        unknown = min(self.since("hold"), self.since("attack")) > 80 and self.seen["strain"] < 10
        if theirs <= 3 or (stunned and theirs <= 8) or unknown:
            return action
        return self.dodge("hold")
