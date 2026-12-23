"""The rules of Wickerwood. Every decision is one pick from a numbered list, and nothing else changes it.

All chance comes from the seed, and a saved state goes on exactly as it would have.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace
from typing import Any

from wickerwood.cards import (
    BOSS,
    CARDS,
    CHARMS,
    DEEP,
    EARLY,
    ELITE,
    FOES,
    LATE,
    OFFERED,
    RARITY_WEIGHT,
    SEASONS,
    STARTING_BUNDLE,
    Effect,
)

FLOORS = 20
# Floors with only one place, the same in every wood. All others have three.
FIXED = {1: "fight", 7: "charm", 14: "charm", FLOORS - 1: "rest", FLOORS: "boss"}
START_BARK, HAND, SAP = 60, 5, 3
MAX_HAND = 10
# From this turn on, every foe gains vigour every turn, so no fight can be sat out.
NIGHTFALL, NIGHT_VIGOUR = 10, 2
CARD_PRICE, REMOVE_PRICE, CHARM_PRICE = 40, 50, 110
MASK = (1 << 64) - 1

type Option = tuple[str, ...] | tuple[str, int] | tuple[str, int, int] | tuple[str, str]
type Json = dict[str, Any]


def _mix(value: int) -> int:
    """SplitMix64: a well-spread number from any other, the same on every machine."""
    value = (value + 0x9E3779B97F4A7C15) & MASK
    value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & MASK
    return value ^ (value >> 31)


@dataclass(slots=True)
class FoeState:
    kind: str
    bark: int
    max_bark: int
    step: int
    guard: int = 0
    vigour: int = 0
    burrs: int = 0
    brittle: int = 0
    chill: int = 0

    def move(self) -> tuple[Effect, ...]:
        plan = FOES[self.kind].plan
        return plan[self.step % len(plan)]


@dataclass(slots=True)
class Fight:
    kind: str
    foes: list[FoeState]
    # The end of `draw` is the top. Its order is hidden from the player.
    draw: list[str]
    hand: list[str] = field(default_factory=list)
    spent: list[str] = field(default_factory=list)
    gone: list[str] = field(default_factory=list)
    turn: int = 0
    season: int = 0
    sap: int = 0
    guard: int = 0
    vigour: int = 0
    thorns: int = 0
    roots: int = 0
    damp: int = 0
    cracked: int = 0

    def living(self) -> list[int]:
        return [i for i, foe in enumerate(self.foes) if foe.bark > 0]


class Game:
    """`phase` is one of map, fight, reward, rest, graft, market, prune, won and lost."""

    __slots__ = (
        "acorns",
        "bark",
        "bundle",
        "charms",
        "fight",
        "floor",
        "map",
        "max_bark",
        "offer",
        "phase",
        "picks",
        "place",
        "rolls",
        "seed",
    )

    def __init__(self, seed: int = 0) -> None:
        self.seed = seed & MASK
        self.rolls = 0
        self.phase = "map"
        # The floor last entered, counted from 1, and which of its places. 0 means outside the wood.
        self.floor, self.place = 0, 0
        self.bark = self.max_bark = START_BARK
        self.acorns = 30
        self.bundle = list(STARTING_BUNDLE)
        self.charms: list[str] = []
        self.offer: list[str] = []
        self.fight: Fight | None = None
        self.picks = 0
        self.map = self._draw_map()

    # --- chance ---

    def _roll(self, below: int) -> int:
        self.rolls += 1
        return _mix(self.seed ^ _mix(self.rolls)) % below

    def _shuffle(self, cards: list[str]) -> None:
        for i in range(len(cards) - 1, 0, -1):
            j = self._roll(i + 1)
            cards[i], cards[j] = cards[j], cards[i]

    def _draw_map(self) -> list[list[Json]]:
        """Three lanes. From each place you can go on in the same lane or to one next to it."""
        floors: list[list[Json]] = []
        for floor in range(1, FLOORS + 1):
            if floor in FIXED:
                floors.append([{"kind": FIXED[floor], "to": []}])
                continue
            bag = ["fight"] * 6 + ["rest"] * 2 + ["market"] * 2 + (["elite"] * 3 if floor >= 4 else [])
            floors.append([{"kind": bag[self._roll(len(bag))], "to": []} for _ in range(3)])
        for here, following in itertools.pairwise(floors):
            for lane, place in enumerate(here):
                if len(following) == 1 or len(here) == 1:
                    place["to"] = list(range(len(following)))
                else:
                    aside = [n for n in (lane - 1, lane + 1) if 0 <= n < 3]
                    place["to"] = sorted({lane, aside[self._roll(len(aside))]})
        return floors

    # --- choices ---

    def options(self) -> list[Option]:
        """Everything that can be picked now. Two cards that are the same are listed once."""
        match self.phase:
            case "map":
                ahead = [0] if self.floor == 0 else self.map[self.floor - 1][self.place]["to"]
                return [("go", int(place)) for place in ahead]
            case "fight":
                return self._fight_options()
            case "reward":
                return [*(("take", key) for key in self.offer), ("skip",)]
            case "rest":
                return [("heal",), *([("choose_graft",)] if self._graftable() else [])]
            case "graft":
                return [("graft", key) for key in self._graftable()]
            case "market":
                return self._market_options()
            case "prune":
                return [("prune", key) for key in sorted(set(self.bundle))]
        return []

    def _graftable(self) -> list[str]:
        return sorted({key for key in self.bundle if f"{key}+" in CARDS})

    def _fight_options(self) -> list[Option]:
        fight = self._in_fight()
        found: list[Option] = []
        seen: set[str] = set()
        for place, key in enumerate(fight.hand):
            card = CARDS[key]
            if key in seen or card.cost > fight.sap:
                continue
            seen.add(key)
            if card.aimed:
                found += [("play", place, foe) for foe in fight.living()]
            else:
                found.append(("play", place, -1))
        return [*found, ("end",)]

    def _market_options(self) -> list[Option]:
        found: list[Option] = []
        for key in self.offer:
            if self.acorns >= (CHARM_PRICE if key in CHARMS else CARD_PRICE):
                found.append(("buy", key))
        if self.acorns >= REMOVE_PRICE and len(self.bundle) > HAND:
            found.append(("choose_prune",))
        return [*found, ("leave",)]

    def pick(self, option: Option) -> None:
        """Make one of the current `options()`. The caller must not pass anything else."""
        self.picks += 1
        match option:
            case ("go", int(place)):
                self._enter(place)
            case ("play", int(place), int(foe)):
                self._play(place, foe)
            case ("end",):
                self._end_turn()
            case ("take", str(key)):
                self._gain(key)
                self._leave()
            case ("skip",) | ("leave",):
                self._leave()
            case ("heal",):
                self._heal(self.max_bark * 3 // 10)
                self._leave()
            case ("choose_graft",):
                self.phase = "graft"
            case ("graft", str(key)):
                self.bundle[self.bundle.index(key)] = f"{key}+"
                self._leave()
            case ("buy", str(key)):
                self.acorns -= CHARM_PRICE if key in CHARMS else CARD_PRICE
                self.offer.remove(key)
                self._gain(key)
            case ("choose_prune",):
                self.phase = "prune"
            case ("prune", str(key)):
                self.acorns -= REMOVE_PRICE
                self.bundle.remove(key)
                self.phase = "market"
            case _:
                raise ValueError(f"unknown option {option!r}")

    # --- the way through the wood ---

    def _enter(self, place: int) -> None:
        self.floor, self.place = self.floor + 1, place
        kind = str(self.map[self.floor - 1][place]["kind"])
        match kind:
            case "fight":
                groups = EARLY if self.floor <= 4 else LATE if self.floor <= 12 else DEEP
                self._start_fight(kind, groups[self._roll(len(groups))])
            case "elite":
                self._start_fight(kind, ELITE[self._roll(len(ELITE))])
            case "boss":
                self._start_fight(kind, BOSS)
            case "charm":
                self.phase, self.offer = "reward", self._some_charms(2)
            case "rest":
                self.phase, self.offer = "rest", []
            case "market":
                self.phase, self.offer = "market", [*self._some_cards(3), *self._some_charms(1)]

    def _leave(self) -> None:
        self.phase, self.offer = "map", []

    def _some_cards(self, count: int) -> list[str]:
        found: list[str] = []
        bag = [key for key in OFFERED for _ in range(RARITY_WEIGHT[CARDS[key].rarity])]
        while len(found) < count:
            key = bag[self._roll(len(bag))]
            if key not in found:
                found.append(key)
        return found

    def _some_charms(self, count: int) -> list[str]:
        left = [key for key in CHARMS if key not in self.charms]
        self._shuffle(left)
        return left[:count]

    def _gain(self, key: str) -> None:
        if key not in CHARMS:
            self.bundle.append(key)
            return
        self.charms.append(key)
        if key == "growth_ring":
            self.max_bark += 12
            self.bark += 12

    def _heal(self, amount: int) -> None:
        self.bark = min(self.max_bark, self.bark + amount)

    # --- fights ---

    def _in_fight(self) -> Fight:
        if self.fight is None:
            raise ValueError("there is no fight")
        return self.fight

    def _start_fight(self, kind: str, group: tuple[str, ...]) -> None:
        foes: list[FoeState] = []
        for key in group:
            low, high = FOES[key].bark
            bark = low + self._roll(high - low + 1)
            # The Feller always opens in the same way, so that it can be prepared for.
            step = 0 if kind == "boss" else self._roll(len(FOES[key].plan))
            foes.append(FoeState(key, bark, bark, step))
        draw = list(self.bundle)
        self._shuffle(draw)
        # The first turn moves the wheel on to the season that is rolled here.
        self.fight = Fight(kind, foes, draw, season=self._roll(len(SEASONS)))
        self.phase, self.offer = "fight", []
        if "knotted_rope" in self.charms:
            self.fight.vigour = 1
        self._start_turn()
        if "moss_coat" in self.charms:
            self.fight.guard += 7
        if "crow_feather" in self.charms:
            self._draw(2)

    def _start_turn(self) -> None:
        fight = self._in_fight()
        fight.turn += 1
        fight.season = (fight.season + 1) % len(SEASONS)
        fight.guard = fight.roots
        fight.thorns = 0
        fight.sap = SAP + (1 if fight.turn >= 3 and "rain_barrel" in self.charms else 0)
        self._draw(HAND)

    def _draw(self, count: int) -> None:
        fight = self._in_fight()
        for _ in range(count):
            if len(fight.hand) >= MAX_HAND:
                return
            if not fight.draw:
                if not fight.spent:
                    return
                fight.draw, fight.spent = fight.spent, []
                self._shuffle(fight.draw)
            fight.hand.append(fight.draw.pop())

    def _play(self, place: int, foe: int) -> None:
        fight = self._in_fight()
        key = fight.hand.pop(place)
        card = CARDS[key]
        fight.sap -= card.cost
        blooms = card.season == SEASONS[fight.season]
        for effect in card.does:
            self._do(effect, foe)
        if blooms:
            for effect in card.bloom:
                self._do(effect, foe)
            if "sundial" in self.charms:
                fight.guard += 2
        (fight.gone if card.once else fight.spent).append(key)
        self._after_blows()

    def _do(self, effect: Effect, foe: int) -> None:
        """One effect of a card. An aimed effect on a foe that has just fallen does nothing."""
        fight = self._in_fight()
        name, amount = effect[0], effect[1]
        target = fight.foes[foe] if foe >= 0 else None
        match name:
            case "hit" if target:
                for _ in range(effect[2] if len(effect) == 3 else 1):
                    self._strike(target, amount)
            case "hit_all":
                for one in fight.foes:
                    self._strike(one, amount)
            case "hit_with_guard" if target:
                self._strike(target, fight.guard * amount // 100)
            case "pull_burrs" if target:
                self._lose(target, target.burrs * amount)
                target.burrs = 0
            case "burrs" if target:
                target.burrs += amount + ("queen_bee" in self.charms)
            case "brittle" if target:
                target.brittle += amount
            case "chill" if target:
                target.chill += amount
            case "guard":
                fight.guard += amount
            case "thorns":
                fight.thorns += amount
            case "vigour":
                fight.vigour += amount
            case "roots":
                fight.roots += amount
            case "sap":
                fight.sap += amount
            case "heal":
                self._heal(amount)
            case "draw":
                self._draw(amount)
            case "turn":
                fight.season = (fight.season + amount) % len(SEASONS)
            case _:
                raise ValueError(f"a card cannot do {effect!r}")

    def _strike(self, foe: FoeState, amount: int) -> None:
        if foe.bark <= 0:
            return
        fight = self._in_fight()
        amount += fight.vigour
        if fight.damp:
            amount = amount * 3 // 4
        if foe.brittle:
            amount = amount * 3 // 2
        stopped = min(foe.guard, amount)
        foe.guard -= stopped
        self._lose(foe, amount - stopped)

    @staticmethod
    def _lose(foe: FoeState, amount: int) -> None:
        foe.bark = max(0, foe.bark - amount)

    def _end_turn(self) -> None:
        fight = self._in_fight()
        fight.spent += fight.hand
        fight.hand = []
        # Damp weakens the player's turn, which is over. Cracked matters while the foes act, so it goes later.
        fight.damp = max(0, fight.damp - 1)
        cracked = fight.cracked > 0
        for foe in fight.foes:
            if foe.bark <= 0:
                continue
            foe.guard = 0
            for effect in foe.move():
                self._foe_does(foe, effect)
                if self.bark <= 0:
                    self.phase, self.fight = "lost", None
                    return
            foe.step += 1
            self._lose(foe, foe.burrs)
            foe.burrs = max(0, foe.burrs - 1)
            foe.brittle, foe.chill = max(0, foe.brittle - 1), max(0, foe.chill - 1)
            if fight.turn >= NIGHTFALL:
                foe.vigour += NIGHT_VIGOUR
        fight.cracked -= cracked
        self._after_blows()
        if self.fight is not None:
            self._start_turn()

    def blow(self, foe: FoeState, amount: int) -> int:
        """What one of a foe's blows does before guard, as things stand."""
        amount += foe.vigour
        if foe.chill:
            amount = amount * 3 // 4
        if self._in_fight().cracked:
            amount = amount * 3 // 2
        return amount

    def _foe_does(self, foe: FoeState, effect: Effect) -> None:
        fight = self._in_fight()
        name, amount = effect[0], effect[1]
        match name:
            case "hit":
                for _ in range(effect[2] if len(effect) == 3 else 1):
                    if foe.bark <= 0 or self.bark <= 0:
                        return
                    blow = self.blow(foe, amount)
                    stopped = min(fight.guard, blow)
                    fight.guard -= stopped
                    self.bark = max(0, self.bark - (blow - stopped))
                    self._lose(foe, fight.thorns)
            case "guard":
                foe.guard += amount
            case "vigour":
                foe.vigour += amount
            case "damp":
                fight.damp += amount
            case "cracked":
                fight.cracked += amount
            case "mud":
                fight.spent += ["mud"] * amount
            case _:
                raise ValueError(f"a foe cannot do {effect!r}")

    def _after_blows(self) -> None:
        fight = self._in_fight()
        if fight.living():
            return
        self.fight = None
        if "clay_cup" in self.charms:
            self._heal(4)
        if fight.kind == "boss":
            self.phase = "won"
            return
        self.acorns += 12 + self._roll(9) + (15 if fight.kind == "elite" else 0)
        self.phase, self.offer = "reward", self._some_cards(3)
        if fight.kind == "elite":
            for key in self._some_charms(1):
                self._gain(key)

    # --- saving, copying and measuring ---

    @property
    def floors_cleared(self) -> int:
        """Floors that are done. The one that you stand on counts once its fight is over."""
        return self.floor - (1 if self.phase in ("fight", "lost") else 0)

    def copy(self) -> Game:
        other = object.__new__(Game)
        for name in Game.__slots__:
            setattr(other, name, getattr(self, name))
        other.bundle, other.charms, other.offer = list(self.bundle), list(self.charms), list(self.offer)
        if self.fight is not None:
            f = self.fight
            other.fight = replace(
                f,
                foes=[replace(foe) for foe in f.foes],
                draw=list(f.draw),
                hand=list(f.hand),
                spent=list(f.spent),
                gone=list(f.gone),
            )
        return other

    def imagine(self, seed: int) -> Game:
        """A copy in which all that the player cannot know is drawn anew. For players that look ahead."""
        other = self.copy()
        other.seed = _mix(seed & MASK)
        if other.fight is not None:
            other.fight.draw.sort()
            other._shuffle(other.fight.draw)
        return other

    def to_json(self) -> Json:
        data: Json = {name: getattr(self, name) for name in Game.__slots__ if name != "fight"}
        data["map"] = [[{"kind": p["kind"], "to": list(p["to"])} for p in floor] for floor in self.map]
        # A 64-bit number does not survive every JSON reader.
        data["seed"] = str(self.seed)
        for name in ("bundle", "charms", "offer"):
            data[name] = list(data[name])
        fight = self.fight
        data["fight"] = None
        if fight is not None:
            saved = {name: getattr(fight, name) for name in Fight.__slots__}
            for name in ("draw", "hand", "spent", "gone"):
                saved[name] = list(saved[name])
            saved["foes"] = [{name: getattr(foe, name) for name in FoeState.__slots__} for foe in fight.foes]
            data["fight"] = saved
        return data

    @classmethod
    def from_json(cls, data: Json) -> Game:
        game = object.__new__(cls)
        for name in cls.__slots__:
            setattr(game, name, data[name])
        game.seed = int(data["seed"])
        game.map = [[{"kind": p["kind"], "to": list(p["to"])} for p in floor] for floor in data["map"]]
        game.bundle, game.charms, game.offer = list(data["bundle"]), list(data["charms"]), list(data["offer"])
        if data["fight"] is not None:
            saved = dict(data["fight"])
            saved["foes"] = [FoeState(**foe) for foe in saved["foes"]]
            for name in ("draw", "hand", "spent", "gone"):
                saved[name] = list(saved[name])
            game.fight = Fight(**saved)
        return game
