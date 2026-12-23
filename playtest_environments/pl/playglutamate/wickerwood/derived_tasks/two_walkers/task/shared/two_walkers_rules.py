"""The rules of a fight for two walkers, in which each knows what the other needs.

The Lookout sees how hard each foe is about to strike, but not the season. The Keeper sees the season, but
not the blows. The Keeper holds the wards, which only help against the right foe. The Lookout holds the
twigs, which hit three times as hard in their own season. Both facts are rolled anew each round, so
neither can be worked out from the rounds before.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from wickerwood.cards import SEASONS

LOOKOUT, KEEPER = 0, 1
ROLES = ("Lookout", "Keeper")
SEED = 48
BARK = 32
# Nobody can wait for ever: after this many rounds the run is lost.
NIGHT = 60
HAND, PLAYS = 4, 2
IN_SEASON = 3
# All that each player may say in the whole run, and in one message, in characters.
TALK, LONGEST = 150, 40

TWIGS = tuple((season, strength) for season in SEASONS for strength in (3, 4, 5))
WARDS = (4, 4, 6, 6, 8, 8, 10, 10, 12, 12)
# What a foe is called in Wickerwood, its bark, and the blows that it picks from each round.
FOES = {
    "Ember Vole": (16, (0, 5, 9)),
    "Bogling": (24, (0, 6, 12)),
    "Gloomcap": (28, (0, 0, 16)),
    "Bramble Hog": (38, (0, 9, 15)),
    "Fog Weasel": (32, (4, 8, 14)),
    "Hollow Stag": (50, (0, 10, 20)),
}
FIGHTS = (
    ("Ember Vole", "Bogling"),
    ("Gloomcap", "Ember Vole"),
    ("Bramble Hog", "Bogling"),
    ("Fog Weasel", "Gloomcap"),
    ("Hollow Stag", "Ember Vole"),
    ("Hollow Stag", "Bramble Hog"),
)

type Card = tuple[str, int] | int
# Which card of the hand, counted from 0, and which foe of the fight.
type Play = tuple[int, int]


@dataclass(slots=True)
class Foe:
    name: str
    bark: int
    blow: int = 0


@dataclass(slots=True)
class Team:
    """The whole truth. `stage` is speak, keeper or lookout while the run goes on."""

    seed: int = SEED
    bark: int = BARK
    fight: int = 0
    round: int = 0
    stage: str = "speak"
    season: str = ""
    foes: list[Foe] = field(default_factory=list)
    hands: list[list[Card]] = field(default_factory=lambda: [[], []])
    left: list[int] = field(default_factory=lambda: [TALK, TALK])
    heard: list[str] = field(default_factory=lambda: ["", ""])
    wards: list[int] = field(default_factory=list)
    # What happened in the last round, for both to see.
    news: list[str] = field(default_factory=list)
    status: str = "playing"
    _piles: list[list[Card]] = field(default_factory=lambda: [[], []])
    # Each kind of chance has its own source, so that what one player does cannot move what comes next.
    _luck: dict[str, random.Random] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("season", "blows", "0", "1"):
            self._luck[name] = random.Random(f"{self.seed}/{name}")
        self._next_fight()

    @property
    def turn_of(self) -> int:
        return KEEPER if self.stage == "keeper" else LOOKOUT

    def standing(self) -> list[int]:
        return [i for i, foe in enumerate(self.foes) if foe.bark > 0]

    def _next_fight(self) -> None:
        self.foes = [Foe(name, FOES[name][0]) for name in FIGHTS[self.fight]]
        self._next_round()

    def _next_round(self) -> None:
        if self.round == NIGHT:
            self.status = "lost"
            self.news.append("Night falls before you are through")
            return
        self.round += 1
        self.stage = "speak"
        self.season = self._luck["season"].choice(SEASONS)
        for foe in self.foes:
            foe.blow = self._luck["blows"].choice(FOES[foe.name][1])
        self.wards = [0] * len(self.foes)
        for player, whole in ((LOOKOUT, TWIGS), (KEEPER, WARDS)):
            while len(self.hands[player]) < HAND:
                if not self._piles[player]:
                    left = list(whole)
                    for card in self.hands[player]:
                        left.remove(card)
                    self._luck[str(player)].shuffle(left)
                    self._piles[player] = left
                self.hands[player].append(self._piles[player].pop())

    def why_not_say(self, message: str) -> str:
        """What keeps the one whose turn it is from saying this, or nothing."""
        left = self.left[self.turn_of]
        if len(message) > LONGEST:
            return f"a message has at most {LONGEST} characters, and this one has {len(message)}"
        if len(message) > left:
            return f"you have {left} characters left for the whole run, and this message has {len(message)}"
        return ""

    def _say(self, message: str) -> None:
        who = self.turn_of
        self.left[who] -= len(message)
        self.heard[who] = message

    def speak(self, message: str) -> None:
        """The Lookout's word at the start of a round."""
        self._say(message)
        self.stage = "keeper"

    def why_not_play(self, plays: list[Play]) -> str:
        hand = self.hands[self.turn_of]
        if len(plays) > PLAYS:
            return f"you can play at most {PLAYS} cards in a round"
        if len({card for card, _ in plays}) != len(plays) or any(
            not 0 <= card < len(hand) for card, _ in plays
        ):
            return "each card must be one of your hand, and can be played once"
        if any(foe not in self.standing() for _, foe in plays):
            return "each card must be aimed at a foe that still stands"
        return ""

    def play(self, plays: list[Play], message: str = "") -> None:
        """The Keeper's wards and word, or the Lookout's twigs. After the twigs, the foes strike."""
        who = self.turn_of
        hand = self.hands[who]
        for card, foe in plays:
            if who == KEEPER:
                self.wards[foe] += int(str(hand[card]))
            else:
                self.foes[foe].bark = max(0, self.foes[foe].bark - self.hit(hand[card]))
        self.hands[who] = [card for place, card in enumerate(hand) if place not in {c for c, _ in plays}]
        if who == KEEPER:
            self._say(message)
            self.stage = "lookout"
            return
        self._foes_strike()

    def hit(self, card: Card) -> int:
        assert isinstance(card, tuple)
        return card[1] * (IN_SEASON if card[0] == self.season else 1)

    def _foes_strike(self) -> None:
        """A foe that has fallen strikes no more, also in the round in which it falls."""
        self.news = []
        for place, foe in enumerate(self.foes):
            if foe.bark <= 0:
                continue
            through = max(0, foe.blow - self.wards[place])
            self.bark = max(0, self.bark - through)
            self.news.append(f"{foe.name} struck for {foe.blow}, and {through} came through")
        if self.bark == 0:
            self.status = "lost"
        elif self.standing():
            self._next_round()
        else:
            self.fight += 1
            self.news = [f"Fight {self.fight} is won."]
            if self.fight == len(FIGHTS):
                self.status = "won"
            else:
                self._next_fight()
