"""Play two copies of the submitted bot in one world. They run only through `jail.py`; the game runs here."""

from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from pathlib import Path

from deeproot.blocks import MILESTONES
from deeproot.engine import Game
from deeproot.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from jail import Player, Refused, Stopped, install
from rules import SECONDS, SEEDS, WINS_NEEDED

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict
from interfaces.serialization import JsonObject, JsonValue, canonical_json

SUBMISSION = Path("/submission/bot")
VERDICT = Path("/verdict")
REPLAY_STATES = 60
WAIT: JsonObject = {"name": "wait", "args": {}}


@dataclass(slots=True)
class Played:
    game: Game
    actions: list[list[JsonObject]] = field(default_factory=list)
    problem: str = ""
    replaced: int = 0  # answers that were no action, and became `wait`

    @property
    def rank(self) -> tuple[int, int]:
        return len(self.game.milestones), -self.game.step_count


def understood(answer: JsonValue) -> JsonObject | None:
    if not isinstance(answer, dict) or not isinstance(answer.get("name"), str):
        return None
    args = answer.get("args")
    if args is not None and not isinstance(args, dict):
        return None
    return {"name": answer["name"], "args": args or {}}


def play(seed: int) -> Played:
    """Both see the world as it was before either acts, so neither can answer to the other within a step."""
    played = Played(Game(seed, players=2))
    game = played.game
    with Player(SECONDS, 0) as first, Player(SECONDS, 1) as second:
        while game.status == "playing":
            asked = [game.observe(0), game.observe(1)]
            answers = []
            for number, bot in enumerate((first, second)):
                try:
                    answers.append(understood(bot.ask(asked[number])))
                except Stopped as stopped:
                    played.problem = f"player {number + 1}: {stopped}"
                    return played
            step = []
            for number, action in enumerate(answers):
                try:
                    if action is None:
                        raise ValueError("not an action")
                    game.step(action["name"], action["args"], number)
                except ValueError:
                    played.replaced += 1
                    action = WAIT
                    game.step("wait", {}, number)
                step.append(action)
            played.actions.append(step)
    return played


def replay(seed: int, best: Played) -> Replay:
    """Some states of the best game. `meta.run` has every action, so that a film can be made of all of it."""
    game = Game(seed, players=2)
    start, steps = game.to_json(), []
    every = max(1, -(-len(best.actions) // REPLAY_STATES))
    for number, both in enumerate(best.actions, 1):
        for player, action in enumerate(both):
            game.step(action["name"], action["args"], player)
        if number % every == 0 or number == len(best.actions):
            shown = Action(both[0]["name"], 0, both[0]["args"])
            steps.append(ReplayStep(shown, game.to_json(), f"player 2: {both[1]['name']}"))
    outcome = Status.WON if game.status == "won" else Status.LOST
    meta: JsonObject = {"resimulate": False, "run": {"seed": seed, "actions": best.actions}}
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(steps), outcome, meta)


def summarise(played: list[Played]) -> Verdict:
    count = len(played)
    reached = [len(p.game.milestones) for p in played]
    wins = [p.game.step_count for p in played if p.game.status == "won"]
    worlds = [sum(n > i for n in reached) for i in range(len(MILESTONES))]
    checks = [
        Check(name, there >= WINS_NEEDED, f"{there} of {count} worlds")
        for name, there in zip(MILESTONES, worlds, strict=True)
    ]
    metrics: JsonObject = {
        "wins": len(wins),
        "worlds": count,
        "median_steps_of_wins": statistics.median(wins) if wins else None,
        "games": [
            {
                "milestones": len(p.game.milestones),
                "steps": p.game.step_count,
                "status": p.game.status,
                "replaced_actions": p.replaced,
                "problem": p.problem,
            }
            for p in played
        ],
    }
    average = f"{sum(reached) / count:.1f} of {len(MILESTONES)} milestones on average"
    summary = f"won {len(wins)} of {count} worlds, {average}"
    problems = [p.problem for p in played if p.problem]
    if problems:
        summary += f"; {len(problems)} games were cut short, the first because of {problems[0]}"
    return Verdict(
        passed=len(wins) >= WINS_NEEDED,
        reward=round(len(wins) / count, 4),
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
