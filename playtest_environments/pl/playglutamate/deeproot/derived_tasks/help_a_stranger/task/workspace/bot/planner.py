"""Looks some steps ahead: where to stand so that the worm misses us, while we do our part.

A partner needs only `at_the_root`, `with_the_sword` and `bring_the_worm`. The numbers were set by hand.
"""

import time
from collections import deque

from fighter import SIDES, Fighter
from worm import Watcher, tick


class Planner(Fighter):
    DEPTH, WIDTH = 13, 45

    def __init__(self):
        super().__init__()
        self.watcher = Watcher()
        self.state = None
        self.held = -10  # the last step in which we held
        self.thought = 0.0

    # --- What a partner can do. Each returns the next action, and keeps clear of the worm --------------

    def at_the_root(self):
        """Goes to the root and holds it, sparing the hands. Hands that slipped use the sword instead."""
        return self.with_the_sword(0.0) if self.seen["slipped"] else self.think("hold", lambda step: 0.0)

    def with_the_sword(self, chance=1.0):
        """Stays near the worm, and strikes. `chance`: how likely the other one holds in the next steps."""
        return self.think("strike", lambda step: chance)

    def bring_the_worm(self):
        """Leads the worm to a partner who has lost it, or who is too far away to strike."""
        return self.think("fetch", lambda step: 0.0)

    # --- How it does that ---------------------------------------------------------------------------------

    def act(self, seen):
        begun = time.monotonic()
        try:
            return super().act(seen)
        finally:
            self.thought += time.monotonic() - begun

    def look(self, seen):
        super().look(seen)
        self.steps_to = {}
        self.number = seen["player"]
        them = tuple(self.partner["pos"])
        self.them = them
        # The first piece is the head. While it is out of sight, the watcher works out where it must be.
        trail = tuple(tuple(m["pos"]) for m in self.worm) if self.head else ()
        self.state = self.watcher.look(self.step, self.phase, trail, self.pair(self.me, them))
        if not self.roots:
            self.roots = [spot for spot, letter in self.cells.items() if letter == "H"]

    def pair(self, me, them):
        return (me, them) if self.number == 0 else (them, me)

    def sides(self, spot):
        """The steps that can be taken from a place, remembered."""
        if spot not in self.steps_to:
            self.steps_to[spot] = [(n, to) for n, s in SIDES.items() if (to := self.landing(spot, s))]
        return self.steps_to[spot]

    def at_root(self, spot):
        x, y, z = spot
        return any(max(abs(a - x), abs(b - y - 1), abs(c - z)) <= 2 for a, b, c in self.roots)

    def distances(self, good):
        """How many steps it is from each place around to the nearest good one."""
        spots, queue = {self.me}, deque([self.me])
        while queue and len(spots) < 500:
            spot = queue.popleft()
            for _, to in self.sides(spot):
                if to not in spots:
                    spots.add(to)
                    queue.append(to)
        back = {}
        for spot in spots:
            for _, to in self.sides(spot):
                back.setdefault(to, []).append(spot)
        far = {spot: 0 for spot in spots if good(spot)}
        queue = deque(far)
        while queue:
            spot = queue.popleft()
            for before in back.get(spot, ()):
                if before not in far:
                    far[before] = far[spot] + 1
                    queue.append(before)
        return far

    def think(self, part, shell):
        """The best action for a part: "hold", "strike", or "fetch", which leads the worm to the partner.

        `shell(k)` says how likely the shell is open to our sword k steps from now.
        """
        if not self.state:
            if part == "hold":
                return Fighter.hold(self)
            return self.walk(self.at_root)
        head = self.state[4][0]

        def reach(spot, at):
            return (at[0] - spot[0]) ** 2 + (at[2] - spot[2]) ** 2 + (at[1] - spot[1] - 1) ** 2 <= 7

        if part == "hold":
            far = self.distances(self.at_root)
        elif part == "fetch":
            x, _, z = self.them
            far = self.distances(lambda s: abs(s[0] - x) + abs(s[2] - z) <= 5)
            if not any(spot in far for _, spot in self.sides(self.me)):  # too far to see a way
                far = {spot: abs(spot[0] - x) + abs(spot[2] - z) for spot in (self.me, *self.steps_to)}
        else:
            far = self.distances(lambda s: reach(s, head) and abs(s[0] - head[0]) + abs(s[2] - head[2]) > 1)
        rootlings = [m["pos"] for m in self.seen["mobs"] if m["kind"] == "rootling"]
        blocked = {
            (m["pos"][0], m["pos"][2]) for m in self.seen["mobs"] if m["kind"] in ("rootling", "glowmoth")
        }
        my_cost = 8 * (20 / max(1, self.seen["health"])) ** 0.7
        their_cost = 11 * (20 / max(1, self.partner["health"])) ** 0.7
        mine_dead, theirs_dead = self.seen["health"], self.partner["health"]
        strain = self.seen["strain"]
        slow = self.thought > 13
        depth, width = (5, 8) if slow else (self.DEPTH, self.WIDTH)
        # A node: worth, place, worm, ready to strike at, last held at, first action
        nodes = [(0.0, self.me, self.state, self.struck + 3, self.held, None)]
        ticks = {}
        for k in range(depth):
            step, best = self.step + k, {}
            now = shell(k)
            for worth, spot, worm, ready, held, first in nodes:
                worm_at, stunned = worm[4][0], worm[0] == "stunned"
                body = {(x, z) for x, y, z in worm[4] if -0 <= y - spot[1] <= 1}
                options = []
                gain, action = 0.0, {"name": "wait"}
                next_ready, next_held = ready, held
                if part == "hold" and self.at_root(spot):
                    close = max(abs(worm_at[0] - self.them[0]), abs(worm_at[2] - self.them[2])) <= 5
                    price = 3.0 if stunned else 1.6 if close else 0.8
                    if not close and strain > 8:
                        pull = False  # their sword is far from it: let the hands rest
                    elif self.number == 0 or not close or strain >= 28:
                        # Every other step costs no strain, and holds for the next step too.
                        pull = held < step - 1
                    else:  # They act before us, so only the last step's hold counts. Not needed after a blow.
                        pull = k > 0 or self.partner["act"] != "attack"
                    if pull:
                        action, next_held, gain = {"name": "hold"}, step, price
                    else:
                        gain = price * 0.4
                elif self.head and step >= ready and now > 0.02:
                    if reach(spot, worm_at):
                        gain = (28 if stunned else 14) * now
                        action, next_ready = {"name": "attack", "args": {"id": self.head["id"]}}, step + 3
                    elif not stunned:
                        for i, at in enumerate(worm[4][1 : len(self.worm)], 1):
                            if reach(spot, at):
                                gain, next_ready = 4 * now, step + 3
                                action = {"name": "attack", "args": {"id": self.worm[i]["id"]}}
                                break
                options.append((spot, gain, next_ready, next_held, action))
                for name, to in self.sides(spot):
                    if (to[0], to[2]) in body or (k == 0 and (to[0], to[2]) in blocked):
                        continue
                    if to == self.them:
                        continue
                    options.append((to, -0.05, ready, held, name))
                for to, gain, next_ready, next_held, action in options:
                    key = (worm, to)
                    if key not in ticks:
                        ticks[key] = tick(worm, step + 1, self.pair(to, self.them))
                    after, who, hurt = ticks[key]
                    value = worth + gain * 0.985**k
                    if who is not None:
                        if who == self.number:
                            value -= hurt * my_cost + (600 if hurt >= mine_dead else 0)
                        else:
                            value -= hurt * their_cost + (400 if hurt >= theirs_dead else 0)
                    for x, y, z in rootlings:
                        if k < 4 and abs(x - to[0]) + abs(z - to[2]) <= 1 and abs(y - to[1]) <= 2:
                            value -= 1.5
                    then = (after, to, next_ready, next_held)
                    if then not in best or best[then][0] < value:
                        best[then] = (value, to, after, next_ready, next_held, first or action)
            nodes = sorted(best.values(), key=lambda n: -self.rank(n, part, far, shell, k))[:width]
        first = nodes[0][5]
        if isinstance(first, str):
            return {"name": "move", "args": {"dir": first}}
        if first["name"] == "attack":
            self.struck = self.step
        if first["name"] == "hold":
            self.held = self.step
        return first

    def rank(self, node, part, far, shell, k):
        """The worth of a node, and of where it ends."""
        worth, spot, worm = node[0], node[1], node[2]
        head = worm[4][0]
        flat = abs(head[0] - spot[0]) + abs(head[2] - spot[2])
        if part == "hold":
            worth -= 2.0 * far.get(spot, 20)
        elif part == "strike":
            if worm[0] == "stunned" and self.phase == "stunned":
                worth -= (4.0 if shell(k) > 0.3 else 0.7) * far.get(spot, 20)
            else:
                worth -= 0.5 * max(0, flat - 3)
        elif part == "fetch":
            worth -= 2.0 * far.get(spot, 60)
        else:
            worth -= 0.3 * max(0, 5 - flat) + 0.3 * max(0, flat - 9)
        # Room to go: corners and holes are traps
        return worth + 0.3 * len(self.sides(spot))
