"""Play the submitted bot on hidden worlds until dawn. It runs only through `jail.py`; the game runs here."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from answers import understood
from deeproot.engine import Game
from deeproot.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from goals import DAWN, GOALS, SECONDS
from jail import Player, Refused, Stopped, install
from rules import SCORED, SEEDS, WINS_NEEDED

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict
from interfaces.serialization import JsonObject, canonical_json

SUBMISSION = Path("/submission/bot")
VERDICT = Path("/verdict")
REPLAY_STATES = 60


@dataclass(slots=True)
class Played:
    game: Game
    actions: list[JsonObject] = field(default_factory=list)
    problem: str = ""
    killer: str = ""
    replaced: int = 0  # answers that were no action, and became `wait`

    @property
    def goals(self) -> list[str]:
        """Each counts by itself, also if an earlier one is missing."""
        return [goal for goal in GOALS if goal in self.game.latched]

    @property
    def rank(self) -> tuple[int, int]:
        return len(self.game.milestones), -self.game.step_count


def play(seed: int) -> Played:
    played = Played(Game(seed))
    game = played.game
    with Player(SECONDS) as bot:
        while game.status == "playing" and game.step_count < DAWN:
            try:
                answer = bot.ask(game.observe())
            except Stopped as stopped:
                played.problem = str(stopped)
                break
            action = understood(answer)
            try:
                if action is None:
                    raise ValueError("not an action")
                game.step(action["name"], action["args"])
            except ValueError:
                played.replaced += 1
                action = {"name": "wait", "args": {}}
                game.step("wait")
            played.actions.append(action)
            for event in game.events:
                if event["kind"] == "death":
                    played.killer = event["by"]
    return played


def replay(seed: int, best: Played) -> Replay:
    """Some states of the best game. `meta.run` has every action, so that a film can be made of all of it."""
    game = Game(seed)
    start, steps = game.to_json(), []
    every = max(1, -(-len(best.actions) // REPLAY_STATES))
    for number, action in enumerate(best.actions, 1):
        game.step(action["name"], action["args"])
        if number % every == 0 or number == len(best.actions):
            steps.append(ReplayStep(Action(action["name"], 0, action["args"]), game.to_json(), game.message))
    outcome = Status.WON if len(best.goals) == len(GOALS) else Status.LOST
    meta: JsonObject = {"resimulate": False, "run": {"seed": seed, "actions": best.actions}}
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(steps), outcome, meta)


def summarise(played: list[Played]) -> Verdict:
    count = len(played)
    complete = sum(len(p.goals) == len(GOALS) for p in played)
    reached = sum(len(p.goals) for p in played)
    checks = [
        Check(goal, there >= WINS_NEEDED, f"{there} of {count} worlds")
        for goal in GOALS
        for there in [sum(goal in p.goals for p in played)]
    ]
    metrics: JsonObject = {
        "complete": complete,
        "worlds": count,
        "games": [
            {
                "goals": p.goals,
                "milestones": len(p.game.milestones),
                "steps": p.game.step_count,
                "status": p.game.status,
                "killed_by": p.killer,
                "replaced_actions": p.replaced,
                "problem": p.problem,
            }
            for p in played
        ],
    }
    average = f"{reached / count:.1f} of {len(GOALS)} goals on average"
    summary = f"all goals in {complete} of {count} worlds, {average}"
    problems = [p.problem for p in played if p.problem]
    if problems:
        summary += f"; {len(problems)} games were cut short, the first because {problems[0]}"
    return Verdict(
        passed=complete >= WINS_NEEDED,
        reward=round(sum(goal in p.goals for p in played for goal in SCORED) / (count * len(SCORED)), 4),
        summary=summary,
        checks=tuple(checks),
        metrics=metrics,
    )


def grade() -> tuple[Verdict, Replay | None]:
    try:
        install(SUBMISSION)
    except Refused as error:
        return Verdict(passed=False, reward=0.0, summary=str(error)), None
    played = [play(seed) for seed in SEEDS]
    best = max(range(len(played)), key=lambda i: played[i].rank)
    recording = replay(SEEDS[best], played[best]) if played[best].actions else None
    return summarise(played), recording


def main() -> None:
    verdict, recording = grade()
    if recording is not None:
        (VERDICT / "replay.json").write_text(canonical_json(recording.to_json()), encoding="utf-8")
    (VERDICT / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
