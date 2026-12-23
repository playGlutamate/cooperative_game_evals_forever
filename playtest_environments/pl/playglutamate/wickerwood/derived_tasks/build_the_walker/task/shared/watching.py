"""What a bot sees before every pick: all that a person playing would know, as plain JSON."""

from __future__ import annotations

from typing import Any

from wickerwood.cards import SEASONS
from wickerwood.engine import Game


def observe(game: Game) -> dict[str, Any]:
    """Named as in `engine.py`. The seed and the order of the cards to draw are left out."""
    fight = game.fight
    return {
        "phase": game.phase,
        "floor": game.floor,
        "place": game.place,
        "bark": game.bark,
        "max_bark": game.max_bark,
        "acorns": game.acorns,
        "bundle": sorted(game.bundle),
        "charms": list(game.charms),
        "map": [[{"kind": p["kind"], "to": list(p["to"])} for p in floor] for floor in game.map],
        "picks": game.picks,
        "fight": None
        if fight is None
        else {
            "kind": fight.kind,
            "turn": fight.turn,
            "season": SEASONS[fight.season],
            "sap": fight.sap,
            "guard": fight.guard,
            "vigour": fight.vigour,
            "thorns": fight.thorns,
            "roots": fight.roots,
            "damp": fight.damp,
            "cracked": fight.cracked,
            "hand": list(fight.hand),
            "draw": sorted(fight.draw),
            "spent": sorted(fight.spent),
            "gone": sorted(fight.gone),
            "foes": [
                {
                    "kind": foe.kind,
                    "bark": foe.bark,
                    "max_bark": foe.max_bark,
                    "step": foe.step,
                    "guard": foe.guard,
                    "vigour": foe.vigour,
                    "burrs": foe.burrs,
                    "brittle": foe.brittle,
                    "chill": foe.chill,
                }
                for foe in fight.foes
            ],
        },
        "options": [list(option) for option in game.options()],
    }
