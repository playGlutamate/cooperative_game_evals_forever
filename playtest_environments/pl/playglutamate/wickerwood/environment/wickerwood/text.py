"""The game in plain words: everything the player may know, and nothing else."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from wickerwood.cards import CARDS, CHARMS, FOES, SEASONS, Card, Effect
from wickerwood.engine import (
    CARD_PRICE,
    CHARM_PRICE,
    FLOORS,
    NIGHT_VIGOUR,
    NIGHTFALL,
    REMOVE_PRICE,
    FoeState,
    Game,
    Option,
)

WORDS = {
    "hit_all": "hit every foe for {}",
    "hit_with_guard": "hit for {}% of your guard",
    "pull_burrs": "the foe loses {} bark for each of its burrs, and the burrs are gone",
    "burrs": "put {} burrs on the foe",
    "brittle": "make the foe brittle for {}",
    "chill": "chill the foe for {}",
    "guard": "gain {} guard",
    "thorns": "gain {} thorns",
    "vigour": "gain {} vigour",
    "roots": "gain {} roots",
    "sap": "gain {} sap",
    "heal": "heal {} bark",
    "draw": "draw {}",
    "turn": "the wheel turns on by {} season",
}
FOE_WORDS = {
    "guard": "gain {} guard",
    "vigour": "gain {} vigour",
    "damp": "make you damp for {}",
    "cracked": "crack your bark for {}",
    "mud": "put {} Mud into your cards",
}
PLACES = {
    "fight": "a fight",
    "elite": "a hard fight, with a charm to win",
    "rest": "a place to rest",
    "market": "a market",
    "charm": "a charm",
    "boss": "the Feller",
}
RULES = f"""\
You are a walker woven from willow. Cross the wood, {FLOORS} floors, and beat the Feller on the last
one. If your bark falls to 0, the run is over.

FIGHTS. Each turn you draw 5 cards and have 3 sap to play them with. Then you end the turn, your hand is
put aside, and each foe does what it said it would. When no cards are left to draw, the ones put aside
are shuffled and drawn again.
- Guard stops damage. Yours is gone when your next turn starts, and a foe's when it acts again.
- The season wheel turns by one every turn: spring, summer, autumn, winter, and round again. A card
  played in its own season BLOOMS: it also does what its bloom says.
- Vigour adds to every hit. It lasts for the fight.
- Roots are guard that you get again at the start of every turn. Thorns hurt a foe for each hit it
  lands, this turn.
- A foe loses bark equal to its burrs after it acts. Then it has 1 burr less.
- Brittle foes take half as much again from hits. Chilled foes hit for a quarter less. Damp: you hit for
  a quarter less. Cracked: hits on you do half as much again. These four wear off by 1 every turn.
- Once: the card can be played once in each fight.
- From turn {NIGHTFALL} on, every foe gains {NIGHT_VIGOUR} vigour every turn.

BETWEEN FIGHTS. A fight won gives acorns and a card, if you want one: a small bundle brings its good
cards round more often. At a rest you heal, or graft a card, which makes it better for good. A market
sells cards and charms, and takes cards out of your bundle."""


def effect_words(effect: Effect) -> str:
    if effect[0] == "hit":
        return f"hit for {effect[1]}" + (f", {effect[2]} times" if len(effect) == 3 else "")
    return WORDS[effect[0]].format(effect[1])


def card_words(key: str) -> str:
    card: Card = CARDS[key]
    if key == "mud":
        return "Mud (1 sap): does nothing. Once"
    text = f"{card.name} ({card.cost} sap): {'; '.join(map(effect_words, card.does))}"
    if card.season:
        text += f". Blooms in {card.season}: {'; '.join(map(effect_words, card.bloom))}"
    return text + (". Once" if card.once else "")


def foe_move_words(move: Iterable[Effect]) -> str:
    return " and ".join(
        effect_words(effect) if effect[0] == "hit" else FOE_WORDS[effect[0]].format(effect[1])
        for effect in move
    )


def _blow_words(game: Game, foe: FoeState) -> str:
    """What the foe will do now, with its hits as they would land if nothing changed."""
    parts: list[str] = []
    for effect in foe.move():
        if effect[0] == "hit":
            blow = game.blow(foe, effect[1])
            parts.append(f"hit you for {blow}" + (f", {effect[2]} times" if len(effect) == 3 else ""))
        else:
            parts.append(foe_move_words((effect,)))
    return " and ".join(parts)


def _marks(pairs: Iterable[tuple[str, int]]) -> str:
    shown = [f"{name} {value}" for name, value in pairs if value]
    return f" ({', '.join(shown)})" if shown else ""


def foe_name(game: Game, place: int) -> str:
    """Foes of the same kind are told apart by a letter."""
    foes = game.fight.foes if game.fight else []
    name = FOES[foes[place].kind].name
    same = [i for i, foe in enumerate(foes) if foe.kind == foes[place].kind]
    return name if len(same) == 1 else f"{name} {'ABC'[same.index(place)]}"


def _listed(cards: Iterable[str]) -> str:
    """Always in the order of the alphabet, so a list never gives away what comes next."""
    counted = sorted(Counter(CARDS[key].name for key in cards).items())
    return ", ".join(name if n == 1 else f"{n} x {name}" for name, n in counted) or "none"


def _fight_lines(game: Game) -> list[str]:
    fight = game.fight
    if fight is None:
        return []
    own = _marks(
        (
            ("guard", fight.guard),
            ("vigour", fight.vigour),
            ("roots", fight.roots),
            ("thorns", fight.thorns),
            ("damp", fight.damp),
            ("cracked", fight.cracked),
        )
    )
    season = SEASONS[fight.season].upper()
    following = SEASONS[(fight.season + 1) % 4]
    lines = [
        f"Turn {fight.turn}. The season is {season}, then {following}. Sap: {fight.sap}.",
        f"You{own or ' have no guard'}.",
        "",
    ]
    for place in fight.living():
        foe = fight.foes[place]
        marks = _marks(
            (
                ("guard", foe.guard),
                ("vigour", foe.vigour),
                ("burrs", foe.burrs),
                ("brittle", foe.brittle),
                ("chilled", foe.chill),
            )
        )
        plan = FOES[foe.kind].plan
        order = [plan[(foe.step + n) % len(plan)] for n in range(1, len(plan))]
        lines.append(f"{foe_name(game, place)}: {foe.bark}/{foe.max_bark} bark{marks}")
        lines.append(f"  now it will {_blow_words(game, foe)}")
        lines.append(f"  after that: {'; then '.join(map(foe_move_words, order))}")
    lines += [
        "",
        f"Hand: {_listed(fight.hand)}",
        f"Still to draw, order unknown: {_listed(fight.draw)}",
        f"Put aside: {_listed(fight.spent)}",
    ]
    return lines


def _map_lines(game: Game) -> list[str]:
    lines = ["The way ahead. Lanes are L, M and R, and after each place are the lanes you can go on to:"]
    for number in range(game.floor + 1, FLOORS + 1):
        places = game.map[number - 1]
        shown: list[str] = []
        for lane, place in enumerate(places):
            name = "" if len(places) == 1 else f"{'LMR'[lane]} "
            onward = place["to"] if number < FLOORS and len(game.map[number]) == 3 else []
            shown.append(
                f"{name}{place['kind']}" + (f" > {''.join('LMR'[n] for n in onward)}" if onward else "")
            )
        lines.append(f"  floor {number}: {' | '.join(shown)}")
    return lines


def option_words(game: Game, option: Option) -> str:
    match option:
        case ("go", int(place)):
            floor = game.map[game.floor]
            lane = "" if len(floor) == 1 else f"{'LMR'[place]}: "
            return f"Go on to {lane}{PLACES[str(floor[place]['kind'])]}"
        case ("play", int(place), int(foe)) if game.fight:
            key = game.fight.hand[place]
            season = SEASONS[game.fight.season]
            words = card_words(key) + (" [BLOOMS NOW]" if CARDS[key].season == season else "")
            return f"Play {words}" + (f" -> {foe_name(game, foe)}" if foe >= 0 else "")
        case ("end",):
            return "End the turn"
        case ("take" | "buy" as verb, str(key)):
            words = f"{CHARMS[key][0]}, a charm: {CHARMS[key][1]}" if key in CHARMS else card_words(key)
            price = f" for {CHARM_PRICE if key in CHARMS else CARD_PRICE} acorns" if verb == "buy" else ""
            return f"{verb.capitalize()}{price} {words}"
        case ("skip",):
            return "Take nothing"
        case ("heal",):
            return f"Rest and heal {game.max_bark * 3 // 10} bark"
        case ("choose_graft",):
            return "Graft a card"
        case ("graft", str(key)):
            return f"Graft {CARDS[key].name} into {card_words(key + '+')}"
        case ("choose_prune",):
            return f"Pay {REMOVE_PRICE} acorns to take a card out of your bundle"
        case ("prune", str(key)):
            return f"Take out one {CARDS[key].name}"
        case ("leave",):
            return "Leave the market"
    raise ValueError(f"unknown option {option!r}")


def describe(game: Game) -> str:
    """The whole position and a numbered list of what can be picked."""
    if game.phase == "won":
        return "The Feller has fallen, and the wood stands. YOU WON."
    if game.phase == "lost":
        return f"Your bark is gone. You lost on floor {game.floor} of {FLOORS}."
    lines = [f"Floor {game.floor} of {FLOORS}. Bark: {game.bark}/{game.max_bark}. Acorns: {game.acorns}."]
    if game.charms:
        lines.append("Charms: " + " ".join(f"{CHARMS[k][0]} ({CHARMS[k][1]})" for k in game.charms))
    if game.phase == "fight":
        lines += _fight_lines(game)
    else:
        lines.append(f"Your bundle, {len(game.bundle)} cards: {_listed(game.bundle)}")
        lines += _map_lines(game)
    lines += ["", "Pick one:"]
    lines += [f"{n}. {option_words(game, option)}" for n, option in enumerate(game.options(), 1)]
    return "\n".join(lines)
