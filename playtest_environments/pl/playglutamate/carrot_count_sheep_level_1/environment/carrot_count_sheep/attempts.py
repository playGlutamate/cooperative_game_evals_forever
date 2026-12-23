"""The posted attempts at this level, so that a player who wins can compare and watch them."""

from __future__ import annotations

import json

from carrot_count_sheep.env import ROOT
from interfaces.serialization import JsonObject

ROLLOUTS = ROOT.parent / "derived_tasks" / "basic_play_test" / "rollouts"


def posted_attempts() -> list[JsonObject]:
    """Wins first, shortest first. Empty when the level is used without its rollouts."""
    attempts = []
    for file in sorted(ROLLOUTS.glob("*/*/replay.json")):
        replay = json.loads(file.read_text(encoding="utf-8"))
        rollout = json.loads((file.parent / "rollout.json").read_text(encoding="utf-8"))
        verdict = rollout["verdict"]
        attempts.append(
            {
                "model": rollout["model"],
                "won": verdict["passed"],
                "moves": verdict["metrics"]["actions_used"],
                "shortest": verdict["metrics"]["optimal_actions"],
                "note": "\n\n".join(rollout["final_messages"]),
                "states": [replay["initial_state"], *(step["state"] for step in replay["steps"])],
            }
        )
    return sorted(attempts, key=lambda attempt: (not attempt["won"], attempt["moves"]))
