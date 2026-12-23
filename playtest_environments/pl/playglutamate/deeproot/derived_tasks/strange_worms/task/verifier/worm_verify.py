"""Lets the submitted learner practise with each hidden worm, and then fights with the tactics that it chose.

The learner runs only through `jail.py`. The worms, the fights and the count of the steps are here.
"""

from __future__ import annotations

import json
import random
import statistics
from dataclasses import dataclass, field
from pathlib import Path

from jail import Player, Refused, Stopped, install
from strange import Tactics, Worm, fight
from worm_rules import BUDGET, PASS, SECONDS, SEEDS, TESTS

from interfaces import Check, Verdict, canonical_json
from interfaces.serialization import JsonObject, JsonValue

SUBMISSION = Path("/submission/learner")
VERDICT = Path("/verdict")


@dataclass(slots=True)
class Lesson:
    won: int = 0  # of the fights that count
    practice: list[JsonObject] = field(default_factory=list)
    chosen: Tactics = field(default_factory=Tactics)
    problem: str = ""


def read(answer: JsonValue) -> tuple[str, Tactics]:
    """`practise` or `choose`, and with what. Raises ValueError for anything else."""
    if not isinstance(answer, dict) or len(answer) != 1:
        raise ValueError("the answer is neither a practice nor a choice")
    (what, tactics) = next(iter(answer.items()))
    if what not in ("practise", "choose"):
        raise ValueError("the answer is neither a practice nor a choice")
    return what, Tactics.read(tactics)


def teach(seed: int) -> Lesson:
    """One worm. A learner that fails, or answers with nonsense, fights with the tactics nobody has tuned."""
    chance = random.Random(seed)
    worm = Worm.random(random.Random(chance.getrandbits(64)))
    lesson, left = Lesson(), BUDGET
    last: JsonObject | None = None
    try:
        with Player(SECONDS) as learner:
            while True:
                what, tactics = read(learner.ask({"steps_left": left, "last": last}))
                if what == "choose":
                    lesson.chosen = tactics
                    break
                if left == 0:
                    raise ValueError("no steps are left to practise with")
                outcome = fight(worm, tactics, chance.getrandbits(64), left)
                left -= outcome.steps
                last = {
                    "tactics": tactics.to_json(),
                    "won": outcome.won,
                    "steps": outcome.steps,
                    "broken_off": outcome.broken_off,
                }
                lesson.practice.append(last)
    except (Stopped, ValueError) as error:
        lesson.problem = str(error)[:200]
    # The luck of these fights does not depend on what was practised.
    luck = random.Random(f"tests {seed}")
    lesson.won = sum(fight(worm, lesson.chosen, luck.getrandbits(64)).won for _ in range(TESTS))
    return lesson


def summarise(lessons: list[Lesson]) -> Verdict:
    shares = [lesson.won / TESTS for lesson in lessons]
    mean = statistics.fmean(shares)
    problems = [lesson.problem for lesson in lessons if lesson.problem]
    summary = f"won {mean:.3f} of the fights that count, with {len(lessons)} worms"
    if problems:
        summary += f"; {len(problems)} lessons went wrong, the first because {problems[0]}"
    fights = [len(lesson.practice) for lesson in lessons]
    return Verdict(
        passed=mean >= PASS,
        reward=round(mean, 4),
        summary=summary,
        checks=(Check(f"wins at least {PASS} of the fights", mean >= PASS, f"{mean:.3f}"),),
        metrics={
            "worms": len(lessons),
            "share_won": round(mean, 4),
            "worms_beaten_mostly": sum(share > 0.5 for share in shares),
            "practice_fights_with_each": round(statistics.fmean(fights), 2),
            "practice_steps_with_each": round(
                statistics.fmean(sum(int(p["steps"]) for p in lesson.practice) for lesson in lessons), 1
            ),
            "lessons_gone_wrong": len(problems),
        },
    )


def grade() -> Verdict:
    try:
        install(SUBMISSION)
    except Refused as error:
        return Verdict(passed=False, reward=0.0, summary=str(error))
    return summarise([teach(seed) for seed in SEEDS])


def main() -> None:
    verdict = json.loads(canonical_json(grade().to_json()))
    (VERDICT / "verdict.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
