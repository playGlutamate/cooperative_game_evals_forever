"""Weighs guesses about the stranger's habit, and learns whether what they say is true.

By another author, who had read the instruction and the README, but neither the solution nor the hidden
strangers.
"""

import math

from planner import Planner

AHEAD = 24
OTHER = {"hold": "strike", "strike": "hold", None: None}
MATCH, MISS = math.log(0.9), math.log(0.1)


class Bot(Planner):
    def __init__(self):
        super().__init__()
        self.mine, self.phases, self.hurt, self.told = [], [], [], []
        self.role, self.now = None, []
        self.guesses = self.make()
        self.weight = [prior for _, prior in self.guesses]

    def make(self):
        """Each guess: what they do, by time, my parts, phases, their health and my words. And its odds."""
        other = {"hold": "strike", "strike": "hold", None: None}
        out = [(lambda t, m, p, h, w, same=part: same, 0.0) for part in ("hold", "strike")]
        # Goes on with what they do now: for all who change for reasons that are not guessed here
        out.append(
            (
                lambda t, m, p, h, w: self.now[min(max(0, t - 1), len(self.now) - 1)] if self.now else None,
                -1.0,
            )
        )
        for lag in (1, 3, 6, 10, 15):
            out.append((lambda t, m, p, h, w, g=lag: m[max(0, t - g)] if m else None, -2.0))
            out.append((lambda t, m, p, h, w, g=lag: other[m[max(0, t - g)]] if m else None, -1.5))
            out.append((lambda t, m, p, h, w, g=lag: w[max(0, t - g)] if w else None, -2.0))
        for size in (10, 15, 20, 25, 30, 40, 50):
            for first, second in (("hold", "strike"), ("strike", "hold")):
                for shift in range(0, size, 5):
                    out.append(
                        (
                            lambda t, m, p, h, w, s=size, a=first, b=second, c=shift: (
                                a if (t + c) // s % 2 == 0 else b
                            ),
                            -4.5,
                        )
                    )
        for named in ("stunned", "charge", "circle"):
            for a in ("hold", "strike"):
                out.append(
                    (lambda t, m, p, h, w, n=named, a=a: a if p[min(t, len(p) - 1)] == n else other[a], -2.5)
                )
        for edge in (8, 12, 16):
            for a in ("hold", "strike"):
                out.append(
                    (lambda t, m, p, h, w, e=edge, a=a: a if h[min(t, len(h) - 1)] <= e else other[a], -3.0)
                )
        return out

    def observe(self):
        act = self.partner["act"]
        if act in ("hold", "attack"):
            return "hold" if act == "hold" else "strike"
        return None

    def says(self, guess, t, mine, words):
        return guess(t, mine, self.phases, self.hurt, words)

    def plan(self):
        t = len(self.phases)
        self.phases.append(self.phase)
        self.hurt.append(self.partner["health"])
        part = self.observe()
        said_part = self.declared()
        if part and said_part:
            sure = 2.0 if part == "hold" else 0.5
            self.true += sure * (part == said_part)
            self.false += sure * (part != said_part)
        trust = (self.true + 2.0) / (self.true + self.false + 3.0)
        clue = 0.45 if part == "hold" else 0.8
        if said_part and abs(trust - 0.5) > 0.1:
            part, clue = said_part if trust > 0.5 else OTHER[said_part], 0.7 * abs(2 * trust - 1)
        self.now.append(part or (self.now[-1] if self.now else None))
        if part and self.mine:
            for i, (guess, _) in enumerate(self.guesses):
                said = self.says(guess, t - 1, self.mine, self.told)
                self.weight[i] = max(
                    -40.0, self.weight[i] * 0.997 + clue * (MATCH if said == part else MISS if said else -0.7)
                )
        top = max(self.weight)
        odds = sorted(
            ((math.exp(w - top), g) for w, (g, _) in zip(self.weight, self.guesses)), key=lambda x: -x[0]
        )[:14]
        total = sum(o for o, _ in odds)
        now = self.role or "strike"
        best, plan = -1.0, None
        for first in ("hold", "strike"):
            for change in (3, 6, 9, 13, 18, AHEAD):
                roles = [first] * change + [OTHER[first]] * (AHEAD - change)
                mine, words = self.mine + roles, self.told + [OTHER[r] for r in roles]
                good = 0.0
                for odd, guess in odds:
                    late, before = 0, now
                    for k in range(AHEAD):
                        if roles[k] != before:
                            late, before = 3, roles[k]
                        if late:
                            late -= 1
                        elif self.says(guess, t + k, mine, words) == OTHER[roles[k]]:
                            good += odd * 0.96**k
                good /= total
                if first == now:
                    good += 0.6
                if good > best:
                    best, plan = good, roles
        self.role = plan[0]
        word = OTHER[self.role]
        done = self.act_seen() or self.role
        self.mine.append(done)
        self.told.append(word)
        soon = (
            sum(
                o
                for o, g in odds
                if self.says(g, t + 1, self.mine + [self.role] * 3, self.told + [word] * 3) == "hold"
            )
            / total
        )
        action = self.at_the_root() if self.role == "hold" else self.with_the_sword(max(0.35, soon))
        if action and action["name"] in ("hold", "attack"):
            self.shown = "hold" if action["name"] == "hold" else "strike"
            self.mine[-1] = self.shown
        return self.say(word, action)

    shown = None
    true = false = 0.0

    def declared(self):
        words = self.partner["said"].lower()
        hold = max(words.rfind(w) for w in ("i hold", "holding", "i'll hold"))
        strike = max(words.rfind(w) for w in ("i go for", "i strike", "striking", "i attack", "worm"))
        return "hold" if hold > strike else "strike" if strike > hold else None

    def act_seen(self):
        return self.shown
