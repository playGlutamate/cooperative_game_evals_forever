"""BASELINE: the bot of today, untrained, with the hand-written fight of the first bot.

"""BASELINE: today's bot, untrained, with the first bot's hand-written fight and not the learned one.
"""

from __future__ import annotations

from bot import DIRECTION, OPEN, Act, Bot, X, Y, Z, cell, far


class HandFight(Bot):
    dodged = 0

    def fight(self) -> Act | None:
        """Stay clear of its circle, step aside from its charge, and strike the head while it is stunned."""
        if self.y >= 14:
            return self.explore(5)
        head = next(m for m in self.o["mobs"] if m["kind"] == "gnaw")
        at = cell(*head["pos"])
        x, y, z = (a - b for a, b in zip(head["pos"], self.o["pos"], strict=True))
        if head["act"] == "charge" and self.charge != "charge":
            self.dodged = 0
        self.charge = head["act"]
        if x * x + z * z + (y - 1) ** 2 <= 7 and self.step - self.last_strike >= 3:
            self.last_strike = self.step
            return {"name": "attack", "args": {"id": head["id"]}}
        if head["act"] == "stunned":
            self.path = [] if len(self.path) < 2 else self.path
            return self.go(f"head {at}", lambda c: far(c, at) <= 2, lambda c: max(0, far(c, at) - 2))
        if head["act"] == "charge" and self.dodged < 2:
            for side in (Z, -Z, X, -X) if abs(x) > abs(z) else (X, -X, Z, -Z):
                n = self.me + side
                if self.is_open(n) and self.is_open(n + Y) and self.map[n - Y] not in OPEN:
                    self.dodged += 1
                    return {"name": "move", "args": {"dir": DIRECTION[side]}}
        for m in self.o["mobs"]:
            if m["kind"] == "gnaw_segment" and self.step - self.last_strike >= 3:
                a, b, c = (p - q for p, q in zip(m["pos"], self.o["pos"], strict=True))
                if a * a + c * c + (b - 1) ** 2 <= 7:
                    self.last_strike = self.step
                    return {"name": "attack", "args": {"id": m["id"]}}
        return {"name": "wait"}
