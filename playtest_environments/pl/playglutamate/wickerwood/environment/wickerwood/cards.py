"""Every card, foe and charm, as plain data. All numbers of the game are here.

An effect is a tuple: its name, then its numbers. `engine.py` says what each one does, and `text.py` puts
it in words.
"""

from __future__ import annotations

from dataclasses import dataclass

SEASONS = ("spring", "summer", "autumn", "winter")

type Effect = tuple[str, int] | tuple[str, int, int]


@dataclass(frozen=True, slots=True)
class Card:
    """`bloom` is added to `does` when the card is played in its own season."""

    name: str
    cost: int
    does: tuple[Effect, ...]
    season: str = ""
    bloom: tuple[Effect, ...] = ()
    aimed: bool = False
    once: bool = False
    rarity: str = "common"


def _pair(
    name: str,
    cost: int,
    does: tuple[Effect, ...],
    better: tuple[Effect, ...],
    *,
    season: str = "",
    bloom: tuple[Effect, ...] = (),
    better_bloom: tuple[Effect, ...] = (),
    better_cost: int | None = None,
    aimed: bool = False,
    once: bool = False,
    rarity: str = "common",
) -> tuple[Card, Card]:
    return (
        Card(name, cost, does, season, bloom, aimed, once, rarity),
        Card(
            f"{name}+",
            cost if better_cost is None else better_cost,
            better,
            season,
            better_bloom or bloom,
            aimed,
            once,
            rarity,
        ),
    )


_PAIRS = {
    # The bundle everyone starts with.
    "twig_jab": _pair("Twig Jab", 1, (("hit", 6),), (("hit", 9),), aimed=True, rarity="starter"),
    "bark_up": _pair("Bark Up", 1, (("guard", 5),), (("guard", 8),), rarity="starter"),
    "turn_the_leaf": _pair(
        "Turn the Leaf",
        1,
        (("turn", 1), ("draw", 1)),
        (("turn", 1), ("draw", 1)),
        better_cost=0,
        rarity="starter",
    ),
    # Spring: growing, drawing, opening a foe up.
    "sapling_shove": _pair(
        "Sapling Shove",
        1,
        (("hit", 5), ("guard", 4)),
        (("hit", 7), ("guard", 6)),
        season="spring",
        bloom=(("draw", 1),),
        aimed=True,
    ),
    "green_tangle": _pair(
        "Green Tangle",
        1,
        (("hit", 4), ("brittle", 1)),
        (("hit", 7), ("brittle", 2)),
        season="spring",
        bloom=(("brittle", 1),),
        aimed=True,
    ),
    "fresh_shoots": _pair(
        "Fresh Shoots",
        0,
        (("draw", 2),),
        (("draw", 3),),
        season="spring",
        bloom=(("sap", 1),),
        once=True,
        rarity="uncommon",
    ),
    "nest": _pair("Nest", 1, (("guard", 7),), (("guard", 10),), season="spring", bloom=(("guard", 4),)),
    # Summer: heat, bees and big blows.
    "sunlash": _pair(
        "Sunlash", 2, (("hit", 13),), (("hit", 17),), season="summer", bloom=(("hit", 9),), aimed=True
    ),
    "swarm": _pair(
        "Swarm", 1, (("burrs", 4),), (("burrs", 6),), season="summer", bloom=(("burrs", 3),), aimed=True
    ),
    "smoulder": _pair(
        "Smoulder", 1, (("hit_all", 5),), (("hit_all", 8),), season="summer", bloom=(("hit_all", 5),)
    ),
    "long_day": _pair(
        "Long Day",
        1,
        (("vigour", 2),),
        (("vigour", 3),),
        season="summer",
        bloom=(("vigour", 1),),
        once=True,
        rarity="uncommon",
    ),
    # Autumn: many small blows, and gathering in.
    "leafstorm": _pair(
        "Leafstorm",
        2,
        (("hit", 3, 4),),
        (("hit", 4, 4),),
        season="autumn",
        bloom=(("hit", 3, 2),),
        aimed=True,
        rarity="uncommon",
    ),
    "conkers": _pair(
        "Conkers", 1, (("hit", 4, 2),), (("hit", 5, 2),), season="autumn", bloom=(("hit", 4),), aimed=True
    ),
    "husk": _pair(
        "Husk",
        1,
        (("guard", 6), ("thorns", 2)),
        (("guard", 8), ("thorns", 3)),
        season="autumn",
        bloom=(("guard", 4),),
    ),
    "windfall": _pair(
        "Windfall",
        1,
        (("heal", 4),),
        (("heal", 6),),
        season="autumn",
        bloom=(("heal", 3),),
        once=True,
        rarity="uncommon",
    ),
    # Winter: ice, roots and waiting.
    "icicle": _pair(
        "Icicle", 1, (("hit", 8),), (("hit", 11),), season="winter", bloom=(("hit", 5),), aimed=True
    ),
    "frostbite": _pair(
        "Frostbite",
        1,
        (("hit", 3), ("chill", 1)),
        (("hit", 5), ("chill", 2)),
        season="winter",
        bloom=(("chill", 1),),
        aimed=True,
    ),
    "snowdrift": _pair(
        "Snowdrift", 2, (("guard", 13),), (("guard", 17),), season="winter", bloom=(("guard", 6),)
    ),
    "deep_roots": _pair(
        "Deep Roots",
        2,
        (("roots", 3),),
        (("roots", 4),),
        season="winter",
        bloom=(("roots", 2),),
        once=True,
        rarity="rare",
    ),
    # No season.
    "lean_in": _pair(
        "Lean In", 2, (("hit_with_guard", 100),), (("hit_with_guard", 140),), aimed=True, rarity="uncommon"
    ),
    "pull_the_burrs": _pair(
        "Pull the Burrs", 1, (("pull_burrs", 2),), (("pull_burrs", 3),), aimed=True, rarity="uncommon"
    ),
    "old_growth": _pair("Old Growth", 3, (("hit", 28),), (("hit", 36),), aimed=True, rarity="rare"),
    "whole_year": _pair(
        "Whole Year",
        2,
        (("hit", 9), ("guard", 9), ("burrs", 3)),
        (("hit", 12), ("guard", 12), ("burrs", 5)),
        aimed=True,
        rarity="rare",
    ),
}

CARDS: dict[str, Card] = {}
for _key, (_plain, _grafted) in _PAIRS.items():
    CARDS[_key] = _plain
    CARDS[f"{_key}+"] = _grafted
# Foes put this into your cards. It does nothing but get in the way.
CARDS["mud"] = Card("Mud", 1, (), once=True, rarity="junk")

STARTING_BUNDLE = ("twig_jab",) * 5 + ("bark_up",) * 4 + ("turn_the_leaf",)
OFFERED = tuple(k for k, (c, _) in _PAIRS.items() if c.rarity != "starter")
RARITY_WEIGHT = {"common": 6, "uncommon": 3, "rare": 1}


@dataclass(frozen=True, slots=True)
class Foe:
    """`plan` is what it does turn after turn, starting anywhere in it. A move is a tuple of effects."""

    name: str
    bark: tuple[int, int]
    plan: tuple[tuple[Effect, ...], ...]


FOES = {
    # Early.
    "bogling": Foe("Bogling", (20, 24), ((("hit", 7),), (("hit", 5), ("guard", 5)), (("vigour", 2),))),
    "gloomcap": Foe("Gloomcap", (22, 26), ((("damp", 2),), (("hit", 8),), (("hit", 8),))),
    "ember_vole": Foe("Ember Vole", (12, 15), ((("hit", 5),), (("hit", 3, 2),))),
    "mudlark": Foe("Mudlark", (14, 18), ((("mud", 1),), (("hit", 6),), (("hit", 7),))),
    # Later.
    "bramble_hog": Foe(
        "Bramble Hog", (42, 48), ((("guard", 10), ("vigour", 2)), (("hit", 11),), (("hit", 5, 3),))
    ),
    "fog_weasel": Foe("Fog Weasel", (30, 35), ((("cracked", 2),), (("hit", 12),), (("hit", 6, 2),))),
    "stump": Foe("Walking Stump", (55, 62), ((("guard", 12),), (("hit", 18),), (("mud", 2),))),
    "wasp_lantern": Foe("Wasp Lantern", (24, 28), ((("hit", 4, 3),), (("damp", 1), ("hit", 6)))),
    # Elites.
    "hollow_stag": Foe("Hollow Stag", (68, 72), ((("hit", 15),), (("vigour", 3),), (("hit", 7, 2),))),
    "mire_mother": Foe(
        "Mire Mother", (74, 80), ((("mud", 2), ("guard", 8)), (("hit", 16),), (("damp", 2), ("hit", 8)))
    ),
    # The end of the wood.
    "feller": Foe(
        "The Feller",
        (165, 165),
        (
            (("cracked", 2), ("guard", 10)),
            (("hit", 16),),
            (("hit", 6, 3),),
            (("vigour", 3), ("mud", 1)),
            (("hit", 24),),
        ),
    ),
}

EARLY = (("bogling",), ("gloomcap",), ("ember_vole", "ember_vole"), ("mudlark", "ember_vole"))
LATE = (
    ("bramble_hog",),
    ("fog_weasel", "ember_vole"),
    ("stump",),
    ("wasp_lantern", "wasp_lantern"),
    ("bogling", "gloomcap"),
    ("fog_weasel", "mudlark"),
)
DEEP = (
    ("bramble_hog", "ember_vole"),
    ("stump", "gloomcap"),
    ("fog_weasel", "fog_weasel"),
    ("wasp_lantern", "bramble_hog"),
    ("stump", "mudlark"),
)
ELITE = (("hollow_stag",), ("mire_mother",))
BOSS = ("feller",)

# What each charm does is in `engine.py`, where its name is used.
CHARMS = {
    "moss_coat": ("Moss Coat", "Start every fight with 7 guard."),
    "crow_feather": ("Crow Feather", "Draw 2 more cards on the first turn of a fight."),
    "queen_bee": ("Queen Bee", "Whenever you put burrs on a foe, put on 1 more."),
    "knotted_rope": ("Knotted Rope", "Start every fight with 1 vigour."),
    "clay_cup": ("Clay Cup", "Heal 4 bark after every fight."),
    "sundial": ("Sundial", "Whenever a card blooms, gain 2 guard."),
    "growth_ring": ("Growth Ring", "12 more bark, now and at most."),
    "rain_barrel": ("Rain Barrel", "On the third turn of a fight and every turn after it, have 1 more sap."),
}
