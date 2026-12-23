"""What the page may know, as plain data: what `describe()` tells a player, and nothing else.

Every field is named here one by one. Nothing is copied from the saved state, which also holds the seed
and the order of the cards.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from typing import Any

from wickerwood.cards import CARDS, CHARMS, FOES, SEASONS, Effect
from wickerwood.engine import (
    CARD_PRICE,
    CHARM_PRICE,
    FLOORS,
    NIGHTFALL,
    REMOVE_PRICE,
    FoeState,
    Game,
    Option,
)
from wickerwood.text import RULES, effect_words, foe_move_words, foe_name, option_words

type Json = dict[str, Any]


def pile(cards: Iterable[str]) -> list[list[Any]]:
    """Each card with its number, always in the order of the alphabet."""
    return [[key, n] for key, n in sorted(Counter(cards).items(), key=lambda item: CARDS[item[0]].name)]


def book() -> Json:
    """Every card and charm there is, in words. The same in every game."""
    cards = {
        key: {
            "name": card.name,
            "cost": card.cost,
            "season": card.season,
            "does": [effect_words(effect) for effect in card.does],
            "bloom": [effect_words(effect) for effect in card.bloom],
            "aimed": card.aimed,
            "once": card.once,
            "rarity": card.rarity,
        }
        for key, card in CARDS.items()
    }
    charms = {key: {"name": name, "words": words} for key, (name, words) in CHARMS.items()}
    prices = {"card": CARD_PRICE, "charm": CHARM_PRICE, "prune": REMOVE_PRICE}
    return {"cards": cards, "charms": charms, "prices": prices, "rules": RULES, "seasons": list(SEASONS)}


def _move(game: Game, foe: FoeState, move: Iterable[Effect]) -> list[Json]:
    """What the foe will do now, with its hits as they would land if nothing changed."""
    return [
        {
            "does": effect[0],
            "amount": game.blow(foe, effect[1]) if effect[0] == "hit" else effect[1],
            "times": effect[2] if len(effect) == 3 else 1,
        }
        for effect in move
    ]


def _fight(game: Game) -> Json | None:
    fight = game.fight
    if fight is None:
        return None
    foes = []
    for place in fight.living():
        foe = fight.foes[place]
        plan = FOES[foe.kind].plan
        later = [plan[(foe.step + n) % len(plan)] for n in range(1, len(plan))]
        foes.append(
            {
                "place": place,
                "kind": foe.kind,
                "name": foe_name(game, place),
                "bark": foe.bark,
                "max_bark": foe.max_bark,
                "guard": foe.guard,
                "vigour": foe.vigour,
                "burrs": foe.burrs,
                "brittle": foe.brittle,
                "chilled": foe.chill,
                "now": _move(game, foe, foe.move()),
                "later": [foe_move_words(move) for move in later],
            }
        )
    return {
        "turn": fight.turn,
        "season": SEASONS[fight.season],
        "night": fight.turn >= NIGHTFALL,
        "sap": fight.sap,
        "guard": fight.guard,
        "vigour": fight.vigour,
        "thorns": fight.thorns,
        "roots": fight.roots,
        "damp": fight.damp,
        "cracked": fight.cracked,
        "foes": foes,
        "hand": pile(fight.hand),
        "draw": pile(fight.draw),
        "aside": pile(fight.spent),
    }


def _option(game: Game, number: int, option: Option) -> Json:
    told: Json = {"number": number, "does": option[0], "words": option_words(game, option)}
    match option:
        case ("go", int(place)):
            told["place"] = place
        case ("play", int(place), int(foe)) if game.fight:
            told |= {"card": game.fight.hand[place], "foe": foe if foe >= 0 else None}
        case ("take" | "buy" | "graft" | "prune", str(key)):
            told["charm" if key in CHARMS else "card"] = key
    return told


def view(game: Game) -> Json:
    return {
        "phase": game.phase,
        "floor": game.floor,
        "floors": FLOORS,
        "place": game.place,
        "bark": game.bark,
        "max_bark": game.max_bark,
        "acorns": game.acorns,
        "charms": list(game.charms),
        "map": [[{"kind": p["kind"], "to": list(p["to"])} for p in floor] for floor in game.map],
        "bundle": [] if game.phase == "fight" else pile(game.bundle),
        "fight": _fight(game),
        "options": [_option(game, n, option) for n, option in enumerate(game.options(), 1)],
    }
