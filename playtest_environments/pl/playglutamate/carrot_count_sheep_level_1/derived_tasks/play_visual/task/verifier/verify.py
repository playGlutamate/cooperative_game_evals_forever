"""Replays the click log from the start and writes the verdict. The log is the only thing it reads."""

from __future__ import annotations

import json
from pathlib import Path

from carrot_count_sheep.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from play_visual_game import CLICK_BUDGET, MouseGame, is_on_screen

from interfaces import Check, Replay, Verdict
from interfaces.serialization import JsonObject, canonical_json

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
MAX_BYTES = 100_000


class BadLog(ValueError):
    """The click log could not have come from a real session."""


def read_clicks(path: Path) -> list[tuple[int, int]]:
    try:
        if path.stat().st_size > MAX_BYTES:
            raise BadLog("the click log is too large")
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, RecursionError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BadLog(f"no readable click log: {type(error).__name__}") from error
    clicks = data.get("clicks") if isinstance(data, dict) else None
    if not isinstance(clicks, list):
        raise BadLog("the click log has no list of clicks")
    if len(clicks) > CLICK_BUDGET:
        raise BadLog(f"{len(clicks)} clicks is over the budget of {CLICK_BUDGET}")
    for click in clicks:
        if not (isinstance(click, list) and len(click) == 2 and is_on_screen(*click)):
            raise BadLog("the click log has a click that is not on the screen")
    return [(x, y) for x, y in clicks]


def reject(reason: str) -> Verdict:
    return Verdict(passed=False, reward=0.0, summary=reason, checks=(Check("valid click log", passed=False),))


def grade(path: Path) -> tuple[Verdict, Replay | None]:
    try:
        clicks = read_clicks(path)
    except BadLog as error:
        return reject(str(error)), None
    game = MouseGame()
    for x, y in clicks:
        game.click(x, y)
    if len(game.clicks) != len(clicks):
        return reject("the click log goes on after the win"), None
    # Every sheep must be penned before the win, so the win itself is the last of the milestones.
    total = game.initial_state["countdown"]
    reward = 1.0 if game.won else game.best_penned / (total + 1)
    metrics: JsonObject = {
        "clicks": len(clicks),
        "clicks_that_did_nothing": game.counts["nothing"],
        "moves": sum(game.counts[d] for d in ("up", "down", "left", "right")),
        "undos": game.counts["undo"],
        "restarts": game.counts["restart"],
        "best_sheep_penned": game.best_penned,
    }
    outcome = "won" if game.won else "not won"
    summary = f"{outcome} in {len(clicks)} clicks, {game.best_penned} of {total} sheep penned at best"
    checks = (Check("valid click log", passed=True), Check("game won within the click budget", game.won))
    replay = Replay(
        ENVIRONMENT_ID, ENVIRONMENT_VERSION, game.initial_state, tuple(game.steps), game.env.status()
    )
    return Verdict(game.won, reward, summary, checks, metrics), replay


def main() -> None:
    verdict, replay = grade(SUBMISSION)
    if replay is not None:
        (OUTPUT / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
    (OUTPUT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
