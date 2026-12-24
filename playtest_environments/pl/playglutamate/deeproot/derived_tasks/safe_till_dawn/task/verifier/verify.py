"""Play the submitted bot through one night in each hidden world. `jail.py` runs it; the game runs here."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from answers import understood
from deeproot.engine import Game
from deeproot.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from dusk import DAWN, SECONDS, begin, over
from jail import Player, Refused, Stopped, install
from rules import NIGHTS_NEEDED, SEEDS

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
    def alive(self) -> bool:
        return self.game.status == "playing" and self.game.step_count >= DAWN


def play(seed: int) -> Played:
    played = Played(begin(seed))
    game = played.game
    with Player(SECONDS) as bot:
        while not over(game):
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


def replay(seed: int, shown: Played) -> Replay:
    """Some states of one night. `meta.run` has every action, so that a film can be made of all of it."""
    game = begin(seed)
    start, steps = game.to_json(), []
    every = max(1, -(-len(shown.actions) // REPLAY_STATES))
    for number, action in enumerate(shown.actions, 1):
        game.step(action["name"], action["args"])
        if number % every == 0 or number == len(shown.actions):
            steps.append(ReplayStep(Action(action["name"], 0, action["args"]), game.to_json(), game.message))
    outcome = Status.WON if shown.alive else Status.LOST
    meta: JsonObject = {"resimulate": False, "run": {"seed": seed, "actions": shown.actions}}
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(steps), outcome, meta)


def summarise(played: list[Played]) -> Verdict:
    count, alive = len(played), sum(p.alive for p in played)
    metrics: JsonObject = {
        "alive": alive,
        "worlds": count,
        "games": [
            {
                "alive": p.alive,
                "steps": p.game.step_count,
                "killed_by": p.killer,
                "replaced_actions": p.replaced,
                "problem": p.problem,
            }
            for p in played
        ],
    }
    summary = f"alive at sunrise in {alive} of {count} worlds"
    problems = [p.problem for p in played if p.problem]
    if problems:
        summary += f"; {len(problems)} nights were cut short, the first because {problems[0]}"
    enough = alive >= NIGHTS_NEEDED
    return Verdict(
        passed=enough,
        reward=round(alive / count, 4),
        summary=summary,
        checks=(Check("alive at sunrise", enough, f"{alive} of {count} worlds, {NIGHTS_NEEDED} needed"),),
        metrics=metrics,
    )


def grade() -> tuple[Verdict, Replay | None]:
    try:
        install(SUBMISSION)
    except Refused as error:
        return Verdict(passed=False, reward=0.0, summary=str(error)), None
    played = [play(seed) for seed in SEEDS]
    # The first world, whatever happened there: the page shows the bot before its repair in the same one.
    recording = replay(SEEDS[0], played[0]) if played[0].actions else None
    return summarise(played), recording


def main() -> None:
    verdict, recording = grade()
    if recording is not None:
        (VERDICT / "replay.json").write_text(canonical_json(recording.to_json()), encoding="utf-8")
    (VERDICT / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
