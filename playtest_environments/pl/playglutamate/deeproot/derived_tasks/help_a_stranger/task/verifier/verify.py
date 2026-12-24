"""Play the submitted partner beside hidden strangers. It runs only through `jail.py`, the rest runs here."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from answers import understood
from deeproot.engine import Game
from deeproot.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from hidden import HIDDEN, SEEDS, WINS_NEEDED
from jail import Player, Refused, Stopped, install
from strangers import SECONDS, begin, over, won

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict
from interfaces.serialization import JsonObject, canonical_json

SUBMISSION = Path("/submission/bot")
VERDICT = Path("/verdict")
REPLAY_STATES = 60
WAIT: JsonObject = {"name": "wait", "args": {}}


@dataclass(slots=True)
class Played:
    game: Game
    stranger: str
    seat: int  # the stranger's number in the game
    actions: list[list[JsonObject]] = field(default_factory=list)
    problem: str = ""
    dead: str = ""
    replaced: int = 0  # answers that were no action, and became `wait`

    @property
    def rank(self) -> tuple[bool, int]:
        return won(self.game), -self.game.step_count


def play(number: int) -> Played:
    """Both see the world as it was before either acts."""
    seed, name = SEEDS[number], list(HIDDEN)[number % len(HIDDEN)]
    played = Played(begin(seed), name, seed % 2)
    game, seat = played.game, played.seat
    stranger = HIDDEN[name](seed)
    with Player(SECONDS) as bot:
        while not over(game):
            theirs = stranger.act(game.observe(seat))
            try:
                answer = understood(bot.ask(game.observe(1 - seat)))
            except Stopped as stopped:
                played.problem = str(stopped)
                break
            step = []
            for player in (0, 1):
                action = theirs if player == seat else answer
                try:
                    if action is None:
                        raise ValueError("not an action")
                    game.step(action["name"], action.get("args", {}), player)
                except ValueError:
                    if player == seat:
                        raise
                    played.replaced += 1
                    action = WAIT
                    game.step("wait", {}, player)
                step.append({"name": action["name"], "args": action.get("args", {})})
            played.actions.append(step)
            for event in game.events:
                if event["kind"] == "death" and "player" in event:
                    played.dead = "stranger" if event["player"] == seat else "partner"
    return played


def replay(seed: int, best: Played) -> Replay:
    """Some states of the best game. `meta.run` has every action, so that a film can be made of all of it."""
    game = begin(seed)
    start, steps = game.to_json(), []
    every = max(1, -(-len(best.actions) // REPLAY_STATES))
    for number, both in enumerate(best.actions, 1):
        for player, action in enumerate(both):
            game.step(action["name"], action["args"], player)
        if number % every == 0 or number == len(best.actions):
            mine, theirs = both[1 - best.seat], both[best.seat]
            shown = Action(mine["name"], 1 - best.seat, mine["args"])
            steps.append(ReplayStep(shown, game.to_json(), f"the stranger: {theirs['name']}"))
    outcome = Status.WON if won(game) else Status.LOST
    meta: JsonObject = {"resimulate": False, "run": {"seed": seed, "actions": best.actions}}
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(steps), outcome, meta)


def summarise(played: list[Played]) -> Verdict:
    count = len(played)
    wins = sum(won(p.game) for p in played)
    beside = {name: [won(p.game) for p in played if p.stranger == name] for name in HIDDEN}
    metrics: JsonObject = {
        "wins": wins,
        "worlds": count,
        "wins_beside": {name: sum(results) for name, results in beside.items()},
        "games": [
            {
                "stranger": p.stranger,
                "won": won(p.game),
                "steps": p.game.step_count,
                "dead": p.dead,
                "replaced_actions": p.replaced,
                "problem": p.problem,
            }
            for p in played
        ],
    }
    summary = f"the worm fell in {wins} of {count} fights, beside {len(HIDDEN)} strangers"
    problems = [p.problem for p in played if p.problem]
    if problems:
        summary += f"; {len(problems)} fights were cut short, the first because {problems[0]}"
    return Verdict(
        passed=wins >= WINS_NEEDED,
        reward=round(wins / count, 4),
        summary=summary,
        checks=(Check("fights won", wins >= WINS_NEEDED, f"{wins} of {count}, {WINS_NEEDED} needed"),),
        metrics=metrics,
    )


def grade() -> tuple[Verdict, Replay | None]:
    try:
        install(SUBMISSION)
    except Refused as error:
        return Verdict(passed=False, reward=0.0, summary=str(error)), None
    played = [play(number) for number in range(len(SEEDS))]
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
