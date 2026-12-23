"""Two bots in one world. Each sees only its own observation, and the few words that its partner says.

The worm's shell opens only while one player holds the heartroot, and only to the other. Hands slip after
30 steps of holding. The strategies differ in nothing but how the two share this.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from bot import FEATURES, MEALS, PHASES, Act, Bot, Cell, Y, cell, climb, far, place, trained

FIGHT = tuple(f"{phase}.{name}" for phase in PHASES for name in FEATURES)


class Knowing(Bot):
    """Knows the rules for two, but pays no attention to its partner: it holds whenever its hands allow."""

    def holding(self) -> bool:
        """Whether this player should be at the heartroot now, not at the worm."""
        return not self.o["slipped"]

    def words(self, *, holds: bool) -> str:
        return ""

    def fight(self) -> Act | None:
        return self.share()

    def descend(self) -> Act | None:
        reached = self.o["milestones"]
        if "boss_down" in reached:
            return self.rest()
        if "rootworld" not in reached or self.o["galls_left"]:
            return super().descend()
        return self.share()

    def rest(self) -> Act | None:
        """The partner carries the heartseed home. Stay alive until the tree blooms."""
        food = [n for n in MEALS if self.count(n)]
        if food and self.o["food"] < 12:
            return {"name": "eat", "args": {"item": food[0]}}
        return self.bunker() or {"name": "wait"}

    def share(self) -> Act | None:
        holds = self.holding()
        head = next((m for m in self.o["mobs"] if m["kind"] == "gnaw"), None)
        role = "hold" if holds else "strike"
        if holds and self.y < 14 and self.called():
            act = self.to_root() or {"name": "hold"}
        elif self.y >= 14 or head is None:
            act = self.to_root() or {"name": "wait"}
        elif not holds and head["act"] == "stunned":
            act = self.close_in(head)
        elif not holds or head["act"] == "charge":
            act = self.dodge(role)  # nobody can hold and dodge at once
        else:
            act = self.to_root()
            if act is None:
                act = {"name": "hold"} if self.sees_a_chance(head) else self.dodge(role)
        return self.speak(act, self.words(holds=holds))

    def dodge(self, role: str) -> Act | None:
        """The learned way to move in the fight, with one set of weights for each part."""
        everything = self.p
        self.p = everything | {n: everything[f"{role}.{n}"] for n in FIGHT}
        act = super().fight()
        self.p = everything
        return act

    def station(self, name: str, letter: str) -> Act | None:
        """The partner may have carried the workbench or the furnace away."""
        act = super().station(name, letter)
        if act == self.craft("workbench") and self.count("plank") < 6:
            return self.planks(6)
        if act == self.craft("furnace") and self.count("stone") < 10:
            return self.gather("s", 1) or self.explore(20)
        return act

    def close_in(self, head: dict[str, Any]) -> Act | None:
        """The worm lies still and its partner's hands are on the root: go to the head and strike."""
        at, (x, y, z) = cell(*head["pos"]), (a - b for a, b in zip(head["pos"], self.o["pos"], strict=True))
        if x * x + z * z + (y - 1) ** 2 <= 7:
            if self.step - self.last_strike < 3:
                return {"name": "wait"}
            self.last_strike = self.step
            return {"name": "attack", "args": {"id": head["id"]}}
        return self.go(f"head {at}", lambda c: far(c, at) <= 2, lambda c: max(0, far(c, at) - 2))

    def called(self) -> bool:
        return False

    def sees_a_chance(self, head: dict[str, Any]) -> bool:
        """When to hold without being asked."""
        calm = self.o["strain"] < self.p["hold_early"]
        return not self.o["slipped"] and (head["act"] == "stunned" or calm)

    last_words = ""

    def speak(self, act: Act | None, words: str) -> Act | None:
        """Says something new only. The partner keeps seeing what was said last."""
        if not act or not words or words == self.last_words:
            return act
        self.last_words = words
        return {"name": act["name"], "args": {**act.get("args", {}), "say": words}}

    def to_root(self) -> Act | None:
        """The next step to a place from which the heartroot can be held, or None when standing there."""
        roots = self.find("H")
        if not roots:
            return self.explore(5)

        def near(c: Cell) -> bool:
            eye = place(c + Y)
            return any(max(abs(a - b) for a, b in zip(eye, place(r), strict=True)) <= 2 for r in roots)

        if near(self.me):
            return None
        return self.go("heartroot", near, lambda c: max(0, min(climb(c, r) for r in roots) - 4))


class Guessing(Knowing):
    """Tosses a coin for its part every 15 steps."""

    def holding(self) -> bool:
        toss = random.Random(self.step // 15 * 2 + self.o["player"]).random()
        return toss < 0.5 and not self.o["slipped"]


class Silent(Knowing):
    """A convention and no words: player 1 always holds and player 2 always strikes."""

    def holding(self) -> bool:
        return bool(self.o["player"] == 0)


class Agreeing(Knowing):
    """Meets at the heartroot before the last gall is cut. One holds, and only when the other calls "now"."""

    mine: bool | None = None
    giving = False
    met = False

    def holding(self) -> bool:
        partner = self.o["partners"][0]
        if self.mine is None:
            self.mine = self.o["player"] == 0
        if partner["said"] == "mine":
            self.giving = False
        if self.mine and (self.o["slipped"] or self.o["health"] < min(self.p["swap_at"], partner["health"])):
            self.mine, self.giving = False, True
        elif not self.mine and partner["said"] == "take" and not self.o["slipped"]:
            self.mine, self.giving = True, False
        return self.mine

    def called(self) -> bool:
        return self.o["partners"][0]["said"] == "now" and not self.o["slipped"]

    def sees_a_chance(self, head: dict[str, Any]) -> bool:
        return False  # the one with the sword decides

    def words(self, *, holds: bool) -> str:
        if holds:
            return "mine"
        if self.giving:
            return "take"
        for m in self.o["mobs"]:
            if m["kind"] == "gnaw":
                x, y, z = (a - b for a, b in zip(m["pos"], self.o["pos"], strict=True))
                if x * x + z * z + (y - 1) ** 2 <= (self.p["call_range"] if m["act"] == "stunned" else 7):
                    return "now"
        return "yours"

    def descend(self) -> Act | None:
        heard = self.o["partners"][0]["said"].split()
        if heard[:1] == ["root"]:  # the partner has found the lair and tells where it is
            self.map[int(heard[1])] = ord("H")
        roots = self.find("H")
        here = f"root {roots[0]}" if roots else ""
        if "rootworld" in self.o["milestones"] and self.o["galls_left"] == 1:
            if roots and (not self.gathered() or self.holding()):
                return self.speak(self.to_root() or {"name": "wait"}, here)
        return self.speak(super().descend(), here) if self.o["galls_left"] else super().descend()

    def gathered(self) -> bool:
        """Both stand near the heartroot, fit to fight. True from then on."""
        root = place(self.find("H")[0])
        spots = (self.o["pos"], self.o["partners"][0]["pos"])
        if all(max(abs(a - b) for a, b in zip(s, root, strict=True)) <= 6 for s in spots):
            self.met = self.met or min(self.o["health"], self.o["partners"][0]["health"]) >= 17
        return self.met


def untrained() -> dict[str, float]:
    """The numbers of the bot that won alone, used for both parts of the fight."""
    alone = trained()
    return (
        alone
        | {"hold_early": 10.0, "swap_at": 8.0, "call_range": 30.0}
        | {f"{role}.{n}": alone[n] for role in ("hold", "strike") for n in FIGHT}
    )


STRATEGIES: dict[str, type[Knowing]] = {
    "knowing": Knowing,
    "guessing": Guessing,
    "silent": Silent,
    "agreeing": Agreeing,
}


def pair(strategy: str, numbers: dict[str, float] | None = None) -> list[Bot]:
    """Two bots of one strategy, with the numbers trained for it if there are any."""
    if numbers is None:
        file = Path(__file__).with_name("training") / "pair" / f"{strategy}.json"
        numbers = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else untrained()
    return [STRATEGIES[strategy](numbers) for _ in range(2)]
