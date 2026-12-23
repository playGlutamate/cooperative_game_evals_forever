"""Walk the submitted bot through hidden woods. It runs only through `jail.py`; the game runs here."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from jail import Player, Refused, Stopped, install
from walker_rules import SECONDS, SEEDS, WINS_NEEDED
from watching import observe
from wickerwood.engine import FLOORS, Game
from wickerwood.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, PICK

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict, canonical_json
from interfaces.serialization import JsonObject, JsonValue

SUBMISSION = Path("/submission/bot")
VERDICT = Path("/verdict")


@dataclass(slots=True)
class Walked:
    game: Game
    picks: list[int] = field(default_factory=list)
    problem: str = ""
    replaced: int = 0  # answers that were not on the list, and became its last number

    @property
    def rank(self) -> tuple[int, int]:
        return self.game.floors_cleared, -len(self.picks)


def walk(seed: int) -> Walked:
    walked = Walked(Game(seed))
    game = walked.game
    with Player(SECONDS) as bot:
        while options := game.options():
            try:
                answer: JsonValue = bot.ask(observe(game))
            except Stopped as stopped:
                walked.problem = str(stopped)
                break
            # `type`, because True is an int too.
            if type(answer) is not int or not 1 <= answer <= len(options):
                walked.replaced += 1
                answer = len(options)
            game.pick(options[answer - 1])
            walked.picks.append(answer)
    return walked


def replay(seed: int, best: Walked) -> Replay:
    game = Game(seed)
    start, steps = game.to_json(), []
    for number in best.picks:
        game.pick(game.options()[number - 1])
        steps.append(ReplayStep(Action(PICK, args={"number": number}), game.to_json()))
    outcome = Status(game.phase) if game.phase in ("won", "lost") else Status.PLAYING
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(steps), outcome)


def summarise(walked: list[Walked]) -> Verdict:
    count = len(walked)
    floors = [w.game.floors_cleared for w in walked]
    wins = sum(w.game.phase == "won" for w in walked)
    marks = {7: "the first charm", 14: "the second charm", 19: "the last rest", FLOORS: "the Feller"}
    reached = {floor: sum(f >= floor for f in floors) for floor in marks}
    metrics: JsonObject = {
        "wins": wins,
        "woods": count,
        "floors_cleared": {str(floor): n for floor, n in sorted(Counter(floors).items())},
        "walks": [
            {
                "floors": w.game.floors_cleared,
                "picks": len(w.picks),
                "status": w.game.phase if w.game.phase in ("won", "lost") else "stopped",
                "replaced_answers": w.replaced,
                "problem": w.problem,
            }
            for w in walked
        ],
    }
    summary = f"won {wins} of {count} woods, {sum(floors) / count:.1f} of {FLOORS} floors on average"
    problems = [w.problem for w in walked if w.problem]
    if problems:
        summary += f"; {len(problems)} walks were cut short, the first because {problems[0]}"
    return Verdict(
        passed=wins >= WINS_NEEDED,
        # Floors alone would say little about good bots, which clear most of them even when they lose.
        reward=round(sum(floors) / (count * FLOORS) / 2 + wins / count / 2, 4),
        summary=summary,
        checks=tuple(
            Check(
                f"floor {floor}, {what}", reached[floor] >= WINS_NEEDED, f"{reached[floor]} of {count} woods"
            )
            for floor, what in marks.items()
        ),
        metrics=metrics,
    )


def grade() -> tuple[Verdict, Replay | None]:
    try:
        install(SUBMISSION)
    except Refused as error:
        return Verdict(passed=False, reward=0.0, summary=str(error)), None
    walked = [walk(seed) for seed in SEEDS]
    best = max(range(len(walked)), key=lambda i: walked[i].rank)
    return summarise(walked), replay(SEEDS[best], walked[best]) if walked[best].picks else None


def main() -> None:
    verdict, recording = grade()
    if recording is not None:
        (VERDICT / "replay.json").write_text(canonical_json(recording.to_json()), encoding="utf-8")
    (VERDICT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
