"""Asks after every fight: which of the worms that I have studied could this be?

`worms.json` has 200 worms, and how often each of 28 tactics beat them and in how many steps. Every practice
fight makes some of them more likely. The next one is fought with the tactics that would win most often, as
far as it knows now. Quick wins are cheap, and a defeat of the favourite rules out many worms at once.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

DATA = json.loads(Path(__file__).with_name("worms.json").read_text(encoding="utf-8"))
TACTICS, WORMS = DATA["tactics"], DATA["worms"]
STEPS_CLIPPED, STEPS_BLUR = 250, 10  # long fights say little more, and eight fights measure a spread badly


class Learner:
    def __init__(self) -> None:
        self.evidence = [0.0] * len(WORMS)
        self.tried = 0

    def act(self, asked: dict) -> dict:
        last = asked["last"]
        if last and not last["broken_off"]:
            self.learn(self.tried, last["won"], last["steps"])
        chances = self.chances()
        if asked["steps_left"] == 0:
            return {"choose": TACTICS[self.best(chances)]}
        self.tried = self.next_test(chances)
        return {"practise": TACTICS[self.tried]}

    def learn(self, tactics: int, won: bool, steps: int) -> None:  # noqa: FBT001
        steps = min(steps, STEPS_CLIPPED)
        for number, worm in enumerate(WORMS):
            share, mean, spread = worm[tactics]
            share = min(0.97, max(0.03, share))
            blur = spread + STEPS_BLUR
            evidence = math.log(share if won else 1 - share) - math.log(blur)
            evidence -= min(3.0, 0.5 * ((steps - min(mean, STEPS_CLIPPED)) / blur) ** 2)
            self.evidence[number] = 0.98 * (self.evidence[number] + evidence)

    def chances(self) -> list[float]:
        top = max(self.evidence)
        weights = [math.exp(e - top) for e in self.evidence]
        total = sum(weights)
        return [w / total for w in weights]

    def next_test(self, chances: list[float]) -> int:
        return self.best(chances)

    def best(self, chances: list[float]) -> int:
        return max(
            range(len(TACTICS)),
            key=lambda i: sum(c * worm[i][0] for c, worm in zip(chances, WORMS, strict=True)),
        )
