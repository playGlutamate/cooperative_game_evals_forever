"""Finds out what makes the partner hold: many simple guesses, and how well each foretold what it did.

A guess is a function of what the partner knows, that says whether it wants to hold in that step.
"""

from collections import namedtuple

# What the partner can go by. The lists have one entry for each step: what we did, and what we said.
Known = namedtuple("Known", "acts words phase health step last said since_hurt")


def always(k):
    return True


def never(k):
    return False


def same(k):
    return k.last


def honest(k):
    return "hold" in k.said


def lying(k):
    return bool(k.said) and "hold" not in k.said


def listens(late, stubborn):
    def guess(k):
        # Does the word that has stood for `late` steps
        words = k.words[-late - 1 :]
        if len(words) > late and words[0] and all(w == words[0] for w in words):
            return words[0] == "hold"
        if len(words) <= late:
            return stubborn
        return k.last

    return guess


def listens_late(late):
    """Does what was said `late` steps ago."""
    return lambda k: len(k.words) > late and k.words[-late - 1] == "hold"


def echoes(window, answer):
    """Holds if we held within the last steps, or, with answer False, if we did not."""
    return lambda k: ("hold" in k.acts[-window:]) == answer


def after(late, answer, start):
    """Does what we did some steps ago, or the opposite. Only holding and striking count."""

    def guess(k):
        for i in range(len(k.acts) - 1 - late, max(-1, len(k.acts) - 60 - late), -1):
            if k.acts[i] in ("hold", "attack"):
                return (k.acts[i] == "hold") == answer
        return start

    return guess


def phases(*which):
    return lambda k: k.phase in which


def wounded(below, answer):
    return lambda k: (k.health < below) == answer


def turns(every, first):
    return lambda k: (k.step // every % 2 == 0) == first


GUESSES = [
    (same, 0.30),
    (always, 0.10),
    (never, 0.10),
    (honest, 0.06),
    (lying, 0.02),
    *((listens(late, start), 0.02) for late in (0, 4, 8, 15, 25, 40) for start in (True, False)),
    *((listens_late(late), 0.015) for late in (3, 6, 10, 15, 20, 30)),
    *((echoes(n, answer), 0.012) for n in (1, 2, 4, 6, 8, 12, 20, 30, 45) for answer in (True, False)),
    *((after(n, answer, start), 0.01) for n in (0, 3, 6, 10, 15, 20, 30) for answer in (True, False)
      for start in (True, False)),
    *((phases(*w), 0.02) for w in (("circle",), ("charge",), ("stunned",), ("circle", "charge"),
                                   ("circle", "stunned"), ("charge", "stunned"))),
    *((wounded(n, answer), 0.005) for n in (6, 8, 10, 12, 14, 16, 18, 20) for answer in (True, False)),
    *((turns(n, first), 0.003) for n in (15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 80, 90, 100, 120)
      for first in (True, False)),
]  # fmt: skip


class Reader:
    def __init__(self):
        self.weights = [w for _, w in GUESSES]
        self.last = False
        self.belief = 0.5

    def learn(self, known, noise, *, wanted):
        """`wanted` is what the partner turned out to want. `noise`: how often that is seen wrongly."""
        for i, (guess, _) in enumerate(GUESSES):
            right = guess(known) == wanted
            self.weights[i] *= 1 - noise if right else noise
        total = sum(self.weights)
        # Never quite sure: a habit may show itself late
        self.weights = [0.999 * w / total + 0.001 * p for w, (_, p) in zip(self.weights, GUESSES)]
        if noise < 0.2:
            self.last = wanted

    def best(self, count):
        order = sorted(range(len(GUESSES)), key=lambda i: -self.weights[i])[:count]
        total = sum(self.weights[i] for i in order)
        return [(GUESSES[i][0], self.weights[i] / total) for i in order]
