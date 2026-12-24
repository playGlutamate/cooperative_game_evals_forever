"""A partner that finds out what the other one goes by, and does what is missing.

The shell is open while exactly one holds. In each step we play a few plans against the best guesses about the
partner, for the next steps, and follow the one that keeps the shell open longest to a sword that can use it.
What we say is part of the plan. `planner.py` then finds the safest way to play our part.
"""

from planner import Planner
from reader import Known, Reader

LIMIT = 30  # steps of holding before the hands slip
AHEAD = 44
ASK = 20  # so many steps we only ask the partner to hold
# (what we do first, for how many steps, what we do then), and the word is the opposite part
PLANS = [("hold", 99, ""), ("strike", 99, ""), *(("hold", n, "strike") for n in (1, 4, 9, 16)),
         *(("strike", n, "hold") for n in (1, 4, 9, 16))]  # fmt: skip
WORD = {"hold": "strike", "strike": "hold"}


class Bot(Planner):
    def __init__(self):
        super().__init__()
        self.reader = Reader()
        self.their_strain, self.they_slipped = 0, False
        self.quiet = 99  # steps since the partner last held
        self.was_slipped = False
        self.acts, self.words = [], []  # ours, one for each step
        self.known = None  # what the partner knew when it chose the step that we see now
        self.part = "strike"
        self.odds = [0.0] * AHEAD  # how likely the partner holds in the coming steps
        self.root_far = 9
        self.refused = 0  # steps in which they could have held in the beginning, and did not
        self.away, self.fetching = 0, False  # steps since a sword was near the worm; leading the worm to it
        self.worst, self.stale = (
            200,
            0,
        )  # the worm's lowest health, and steps since then with our hands at the root

    # --- What the partner did -----------------------------------------------------------------------------

    def to_root(self, spot):
        if not self.roots:
            return 9
        x, _, z = self.roots[0]
        return max(0, abs(x - spot[0]) - 2) + max(0, abs(z - spot[2]) - 2)

    def watch(self):
        act = self.partner["act"]
        far, was_far = self.to_root(self.them), self.root_far
        self.root_far = far
        ready = not self.they_slipped
        if act == "hold":
            self.their_strain += 1
            self.quiet = 0
            self.they_slipped = self.their_strain >= LIMIT
        else:
            self.quiet += 1
            if self.quiet > 1:
                self.their_strain = max(0, self.their_strain - 1)
            # Hidden steps: a wound hides the hold. Then the hands may slip before we have counted to 30
            if self.quiet == 4 and self.their_strain >= 21 and self.at_root(self.them) and self.reader.last:
                self.their_strain, self.they_slipped = 27, True
            self.they_slipped = self.they_slipped and self.their_strain > 0
        slipped = self.seen["slipped"]
        if slipped and not self.was_slipped and self.seen["message"].startswith("two of"):
            self.their_strain, self.they_slipped = LIMIT, True
        elif slipped and not self.was_slipped and act == "hold":
            self.their_strain, self.they_slipped = LIMIT, True
        self.was_slipped = slipped
        if act == "attack":
            self.refused += 3
        elif self.at_root(self.them) and act not in ("hold", "hurt"):
            self.refused += 1
        if self.head and self.head["health"] < self.worst:
            self.worst, self.stale = self.head["health"], 0
        elif self.part == "hold":
            self.stale += 1
        elif self.quiet == 0:
            self.stale = max(0, self.stale - 2)
        if self.known:
            if act == "hold":
                self.reader.learn(self.known, wanted=True, noise=0.03)
            elif ready and act != "hurt" and act != "eat" and self.roots:
                doubt = self.their_strain > 18 and self.quiet < 12
                if self.at_root(self.them) and was_far == 0:
                    self.reader.learn(
                        self.known,
                        wanted=False,
                        noise=0.4 if doubt else 0.25 if act in ("idle", "fall") else 0.1,
                    )
                elif act == "move" and far < was_far:
                    self.reader.learn(self.known, wanted=True, noise=0.45)
                elif was_far > 0 and act in ("move", "attack"):
                    self.reader.learn(self.known, wanted=False, noise=0.4)

    def knows(self, acts, words, phase, step, last, said):
        return Known(acts, words, phase, self.partner["health"], step, last, said, 0)

    # --- What to do ---------------------------------------------------------------------------------------

    def phases_ahead(self):
        """The worm's phase in the coming steps, roughly."""
        if not self.state:
            return ["circle"] * AHEAD
        phase, left = self.state[0], max(1, self.state[1] - self.step)
        if phase == "charge":
            left = min(left, 8)
        order, out = ["circle", "charge", "stunned"], []
        long = {"circle": 26, "charge": 8, "stunned": 14}
        while len(out) < AHEAD:
            out += [phase] * left
            phase = order[(order.index(phase) + 1) % 3]
            left = long[phase]
        return out[:AHEAD]

    def play(self, plan, guess, phases):
        """What a plan is worth if a guess is true, and when the partner then holds."""
        first, count, then = plan
        acts, words = self.acts[-70:], self.words[-70:]
        strain, slipped, last, said = (
            self.their_strain,
            self.they_slipped,
            self.reader.last,
            self.partner["said"],
        )
        mine, stuck = self.seen["strain"], self.seen["slipped"]
        far, my_far, worth, holds = self.root_far, self.to_root(self.me), 0.0, []
        for k in range(AHEAD):
            part = first if k < count else then
            phase = phases[k]
            wants = guess(self.knows(acts, words, phase, self.step + k, last, said))
            last = wants
            theirs = wants and not slipped and far <= 0
            if wants and far > 0:
                far -= 1
            ours = part == "hold" and not stuck and my_far <= 0
            if part == "hold":
                my_far -= 1
            weight = (2.5 if phase == "stunned" else 1.0) * 0.98**k
            if theirs and ours:
                worth -= 14 * 0.98**k
                strain, slipped, mine, stuck = LIMIT, True, LIMIT, True
                theirs = False
            elif theirs:
                worth += weight
                strain += 1
                slipped = strain >= LIMIT
            else:
                if ours:
                    worth += weight * (self.trust if not wants else 0.2)
                strain = max(0, strain - 1)
                slipped = slipped and strain > 0
            if stuck:
                mine -= 1
                stuck = mine > 0
            holds.append(theirs)
            acts.append("hold" if ours else "attack" if part == "strike" and k % 3 == 0 else "move")
            words.append(WORD[part])
        return worth, holds

    def choose(self):
        # Their sword is worth less than ours, and little if it has not hurt the worm for long
        self.trust = 0.6 if self.stale < 70 else 0.3 if self.stale < 130 else 0.12
        phases = self.phases_ahead()
        guesses = self.reader.best(6)
        best = None
        for plan in PLANS:
            worth, odds = 0.6 if plan[0] == self.part else 0.0, [0.0] * AHEAD
            for guess, weight in guesses:
                value, holds = self.play(plan, guess, phases)
                worth += weight * value
                for k, held in enumerate(holds):
                    odds[k] += weight * held
            if best is None or worth > best[0]:
                best = worth, plan, odds
        _, plan, self.odds = best
        self.part = plan[0]
        if self.step < ASK and self.refused < 8:  # first find out whether they hold when asked to
            self.part = "strike"

    def lead(self):
        """A partner who has lost the worm from sight may never come back. Then the worm must come to it."""
        if not self.head:
            return
        x, _, z = self.head["pos"]
        flat = abs(x - self.them[0]) + abs(z - self.them[2])
        self.away = self.away + 1 if flat > 9 and self.part == "hold" else 0
        if self.away > 45:
            self.fetching = True
        if flat <= 7 or self.part != "hold":
            self.fetching = False

    def plan(self):
        self.watch()
        if self.step % 2 == 0 or self.quiet <= 1 or self.odds[0] > 0.3 or self.thought < 6:
            self.choose()
        word = WORD[self.part]
        self.lead()
        if self.fetching and self.part == "hold":
            action = self.think("fetch", lambda k: 0.0)
        elif self.part == "hold" and not self.seen["slipped"]:
            action = self.think("hold", lambda k: 0.0)
        else:
            odds, player = self.odds, self.number
            # A hold counts for the step after it too
            opened = [float(self.quiet == 0), *odds]
            action = self.think("strike", lambda k: max(opened[k], odds[k] if player else 0.0))
        action = action or {"name": "wait"}
        self.acts.append(action["name"])
        self.words.append(word)
        acts, words = self.acts[:-1][-70:], self.words[:-1][-70:]
        phase, said = self.phase or "circle", self.partner["said"]
        self.known = self.knows(acts, words, phase, self.step, self.reader.last, said)
        return self.say(word, action)

    def act(self, seen):
        count = len(self.acts)
        try:
            action = super().act(seen)
        except Exception:  # noqa: BLE001 - a fight goes on without a plan, but not after a crash
            action = self.dodge(self.part) or {"name": "wait"}
        if len(self.acts) == count:  # eating, or a rootling was struck
            self.acts.append(action["name"])
            self.words.append(self.words[-1] if self.words else "")
        return action
