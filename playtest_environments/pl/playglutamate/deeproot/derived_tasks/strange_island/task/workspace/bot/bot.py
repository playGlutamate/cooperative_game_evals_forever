"""Wins the normal game most of the time. Here it crafts by the normal recipes, so it does not get far."""

from __future__ import annotations

from typing import Any

import skills

NORMAL = {
    "plank": {"log": 1},
    "workbench": {"plank": 6},
    "wood_pick": {"plank": 4},
    "wood_axe": {"plank": 3},
    "stone_pick": {"stone": 4, "plank": 2},
    "stone_axe": {"stone": 3, "plank": 2},
    "stone_sword": {"stone": 3, "plank": 1},
    "furnace": {"stone": 10},
    "torch": {"coal": 1, "plank": 1},
    "cooked_meat": {"meat": 1, "plank": 1},
    "ingot": {"iron_ore": 1, "coal": 1},
    "iron_pick": {"ingot": 4, "plank": 2},
    "iron_sword": {"ingot": 4, "plank": 1},
    "iron_helm": {"ingot": 5},
    "iron_plate": {"ingot": 7},
    "iron_boots": {"ingot": 4},
}


class Bot(skills.Bot):
    def act(self, observation: dict[str, Any]) -> dict[str, Any]:
        action = super().act(observation)
        if action["name"] == "craft":
            item = action["args"]["item"]
            action["args"] = {"item": item, "use": NORMAL[item]}
        return action
