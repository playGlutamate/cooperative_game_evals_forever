"""An attempt at this task: its result among the learners that we have measured, and one lesson in 3D.

The record holds no fight of a graded learner, and a submitted learner is never started here. So the lesson is
one of our own learner with a worm that nobody is graded on, and the page says so.
"""

import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
sys.path[:0] = [str(TASK.parents[1] / "environment" / "web"), str(TASK)]

from film_page import assemble, pack  # noqa: E402

BEFORE = sys.modules.pop("jail", None)  # other tasks have a `jail.py` too
import learners  # noqa: E402
import strange  # noqa: E402
from deeproot.film import Recorder  # noqa: E402

sys.modules.pop("jail", None)
if BEFORE is not None:
    sys.modules["jail"] = BEFORE

RULES = learners.worm_verify
OURS = "studied, picks each test (the solution)"
# Not a hidden worm. We chose it because its lesson is short and our learner changes its mind twice.
SHOWN = 100_004
# The table in README.md, from `learners.py`: the share of fights won against 400 other worms.
MEASURED = (
    ("Blind trial and error", 0.03),
    ("Fixed numbers, no practice", 0.20),
    ("Sensible trial and error", 0.23),
    ("Studied worms, always practises alike", 0.44),
    ("Studied worms, practises at random", 0.53),
    ("Studied worms, goes through the tactics in turn", 0.59),
    ("Studied worms, picks each practice fight", 0.69),
)

type Json = dict[str, Any]


@contextmanager
def swapped(owner: Any, name: str, new: Any) -> Iterator[None]:
    old = getattr(owner, name)
    setattr(owner, name, new)
    try:
        yield
    finally:
        setattr(owner, name, old)


def filmed(
    worm: strange.Worm, tactics: strange.Tactics, luck: int, most: int
) -> tuple[strange.Outcome, Json]:
    """The fight that `strange.fight` plays, and what there is to see of it."""
    phases: list[int] = []
    made: list[Recorder] = []

    class Watched(strange.StrangeGame):
        def ready(self, *given: Any) -> None:
            super().ready(*given)
            made.append(Recorder(self))
            phases.append(strange.PHASES.index(self.boss.phase))

        def step(self, *given: Any) -> Any:
            # A blow falls before the worm moves on, so it meets the phase that the last picture shows.
            answer = super().step(*given)
            made[0].frame()
            phases.append(strange.PHASES.index(self.boss.phase))
            return answer

    with swapped(strange, "StrangeGame", Watched):
        outcome = strange.fight(worm, tactics, luck, most)
    film = made[0].film()
    for frame, phase in zip(film["frames"], phases, strict=True):
        if worm.soft[phase] == 1:
            frame["shell"] = "open"  # the player draws it so, and a blow gets through in full
    return outcome, {"film": film, "phases": "".join(map(str, phases))}


def lesson(seed: int) -> Json:
    """A lesson as the grader gives it, with films of the practice and of the first fight that counts."""
    fights: list[Json] = []
    worms: list[strange.Worm] = []

    def fight(worm: strange.Worm, tactics: strange.Tactics, luck: int, *most: int) -> strange.Outcome:
        if not most and any(one["counts"] for one in fights):
            return strange.fight(worm, tactics, luck)
        outcome, seen = filmed(worm, tactics, luck, *most or (strange.LONGEST,))
        strikes = [tactics.circle_strike, tactics.charge_strike, tactics.rest_strike]
        fights.append(
            seen
            | {
                "counts": not most,
                "won": outcome.won,
                "steps": outcome.steps,
                "broken": outcome.broken_off,
                "strikes": [n for n, strike in enumerate(strikes) if strike > 0.5],
            }
        )
        worms.append(worm)
        return outcome

    with swapped(RULES, "fight", fight), swapped(RULES, "Player", RULES.Player):
        won = round(learners.share_won((OURS, seed)) * RULES.TESTS)
    return {"fights": fights, "soft": worms[0].soft, "won": won, "of": RULES.TESTS, "health": worms[0].health}


def percent(share: float, *, passed: bool) -> str:
    text = f"{share * 100:.1f}"
    # Nobody should read that 64.0 was reached when it was not.
    return text if passed or float(text) < RULES.PASS * 100 else f"{share * 100:.2f}"


def facts_of(record: Json, note: str) -> Json:
    verdict = record["verdict"]
    found = verdict.get("metrics") or {}
    told: Json = {
        "who": note,
        "passed": verdict["passed"],
        "mark": RULES.PASS,
        "result": f"No learner could be graded: {verdict['summary']}",
        "facts": [],
        "learners": [{"name": name, "share": share} for name, share in MEASURED],
    }
    if "share_won" not in found:
        return told
    share, worms, wrong = found["share_won"], found["worms"], found["lessons_gone_wrong"]
    told["result"] = (
        f"Its learner won {percent(share, passed=verdict['passed'])}% of {worms * RULES.TESTS:,} fights "
        f"with {worms} worms it had never met. {RULES.PASS * 100:.0f}% was needed."
    )
    told["facts"] = [
        [f"{found['worms_beaten_mostly']} of {worms}", "worms beaten in more than half of the fights"],
        [f"{found['practice_fights_with_each']:g}", "practice fights with each worm, on average"],
        [f"{found['practice_steps_with_each']:g} of {RULES.BUDGET}", "steps of practice used"],
    ]
    if wrong:
        told["facts"].append([f"{wrong} of {worms}", "lessons went wrong"])
    told["learners"].append({"name": "This attempt", "share": share, "own": True})
    return told


def page_of(folder: Path, note: str) -> str:
    record = json.loads((folder / "rollout.json").read_text(encoding="utf-8"))
    told, shown = facts_of(record, note), lesson(SHOWN)
    films = [fight.pop("film") for fight in shown["fights"]]
    facts = json.dumps(told | {"lesson": shown}).replace("<", "\\u003c")
    tags = [f'<script type="application/json" id="told">{facts}</script>']
    for number, film in enumerate(films):
        tags.append(
            f'<script type="text/plain" id="film-{number}">{pack(json.dumps(film).encode())}</script>'
        )
    return assemble("\n".join(tags), page_name=str(HERE / "worms.html"))
