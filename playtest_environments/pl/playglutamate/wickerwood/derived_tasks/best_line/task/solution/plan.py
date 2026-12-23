"""Written from the instruction alone, without the game's code: a simulator and a search of every line."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, NamedTuple

SEASONS = ("spring", "summer", "autumn", "winter")
WORKSPACE = Path("/workspace")


class Foe(NamedTuple):
    bark: int
    guard: int = 0
    vigour: int = 0
    burrs: int = 0
    brittle: int = 0
    chill: int = 0


class State(NamedTuple):
    turn: int
    season: int
    bark: int
    hand: tuple[str, ...]
    drawn: int
    foes: tuple[Foe, ...]
    sap: int = 3
    guard: int = 0
    vigour: int = 0
    roots: int = 0
    thorns: int = 0
    damp: int = 0
    cracked: int = 0

    def add(self, name: str, n: int) -> State:
        return self._replace(**{name: getattr(self, name) + n})

    def with_foe(self, place: int, foe: Foe) -> State:
        return self._replace(foes=(*self.foes[:place], foe, *self.foes[place + 1 :]))

    @property
    def won(self) -> bool:
        return all(foe.bark == 0 for foe in self.foes)


def scaled(n: int, *, weak: bool, strong: bool) -> int:
    if weak:
        n = n * 3 // 4
    return n * 3 // 2 if strong else n


class Planner:
    def __init__(self, cards: dict[str, Any], fight: dict[str, Any]) -> None:
        self.cards, self.fight = cards, fight
        self.known: dict[State, tuple[int, str]] = {}

    def draw(self, state: State, n: int) -> State:
        n = min(n, 10 - len(state.hand))
        new = self.fight["cards"][state.drawn : state.drawn + n]
        assert len(new) == n, "there is always a card to draw"
        return state._replace(hand=tuple(sorted([*state.hand, *new])), drawn=state.drawn + n)

    def strike(self, state: State, place: int, n: int) -> State:
        foe = state.foes[place]
        if foe.bark == 0:
            return state
        n = scaled(n + state.vigour, weak=state.damp > 0, strong=foe.brittle > 0)
        stopped = min(n, foe.guard)
        left = max(0, foe.bark - n + stopped)
        return state.with_foe(place, foe._replace(guard=foe.guard - stopped, bark=left))

    def effect(self, state: State, effect: list[Any], place: int) -> State:
        name, n = effect[0], effect[1]
        match name:
            case "hit":
                for _ in range(effect[2] if len(effect) > 2 else 1):
                    state = self.strike(state, place, n)
            case "hit_all":
                for each in range(len(state.foes)):
                    state = self.strike(state, each, n)
            case "hit_with_guard":
                state = self.strike(state, place, state.guard * n // 100)
            case "burrs" | "brittle" | "chill":
                foe = state.foes[place]
                state = state.with_foe(place, foe._replace(**{name: getattr(foe, name) + n}))
            case "pull_burrs":
                foe = state.foes[place]
                left = max(0, foe.bark - n * foe.burrs)
                state = state.with_foe(place, foe._replace(bark=left, burrs=0))
            case "heal":
                state = state._replace(bark=min(self.fight["most_bark"], state.bark + n))
            case "draw":
                state = self.draw(state, n)
            case "turn":
                state = state._replace(season=(state.season + n) % 4)
            case "guard" | "vigour" | "roots" | "thorns" | "sap":
                state = state.add(name, n)
            case _:
                raise ValueError(name)
        return state

    def play(self, state: State, name: str, place: int) -> State:
        card = self.cards[name]
        hand = list(state.hand)
        hand.remove(name)
        blooms = card["season"] == SEASONS[state.season]
        state = state._replace(hand=tuple(hand), sap=state.sap - card["sap"])
        for effect in [*card["does"], *(card["bloom"] if blooms else [])]:
            state = self.effect(state, effect, place)
        return state

    def end(self, state: State) -> State:
        was_cracked = state.cracked > 0
        state = state._replace(hand=(), damp=max(0, state.damp - 1))
        for place, planned in enumerate(self.fight["foes"]):
            if state.foes[place].bark == 0:
                continue
            state = state.with_foe(place, state.foes[place]._replace(guard=0))
            for effect in planned["plan"][(state.turn - 1) % len(planned["plan"])]:
                state = self.foe_effect(state, effect, place)
                if state.bark == 0:
                    return state
            foe = state.foes[place]
            state = state.with_foe(
                place,
                foe._replace(
                    bark=max(0, foe.bark - foe.burrs),
                    burrs=max(0, foe.burrs - 1),
                    brittle=max(0, foe.brittle - 1),
                    chill=max(0, foe.chill - 1),
                ),
            )
        state = state._replace(
            cracked=state.cracked - was_cracked,
            turn=state.turn + 1,
            season=(state.season + 1) % 4,
            guard=state.roots,
            thorns=0,
            sap=3,
        )
        return state if state.won or state.turn > self.fight["turns"] else self.draw(state, 5)

    def foe_effect(self, state: State, effect: list[Any], place: int) -> State:
        name, n = effect[0], effect[1]
        if name in ("damp", "cracked"):
            return state.add(name, n)
        if name in ("guard", "vigour"):
            foe = state.foes[place]
            return state.with_foe(place, foe._replace(**{name: getattr(foe, name) + n}))
        assert name == "hit"
        for _ in range(effect[2] if len(effect) > 2 else 1):
            foe = state.foes[place]
            if foe.bark == 0 or state.bark == 0:
                break
            blow = scaled(n + foe.vigour, weak=foe.chill > 0, strong=state.cracked > 0)
            stopped = min(blow, state.guard)
            state = state._replace(guard=state.guard - stopped, bark=max(0, state.bark - blow + stopped))
            state = state.with_foe(place, foe._replace(bark=max(0, foe.bark - state.thorns)))
        return state

    def choices(self, state: State) -> list[tuple[str, State]]:
        found: list[tuple[str, State]] = []
        for name in sorted(set(state.hand)):
            card = self.cards[name]
            if card["sap"] > state.sap:
                continue
            if not card["aimed"]:
                found.append((name, self.play(state, name, -1)))
                continue
            for place, foe in enumerate(self.fight["foes"]):
                if state.foes[place].bark:
                    found.append((f"{name} > {foe['name']}", self.play(state, name, place)))
        return [*found, ("end", self.end(state))]

    def best(self, state: State) -> tuple[int, str]:
        """The most bark that can be kept from here, and the play that leads there. -1 means a loss."""
        if state.bark == 0:
            return -1, ""
        if state.won:
            return state.bark, ""
        if state.turn > self.fight["turns"]:
            return -1, ""
        if state not in self.known:
            options = ((self.best(after)[0], play) for play, after in self.choices(state))
            self.known[state] = max(options, key=lambda option: option[0])
        return self.known[state]

    def solve(self) -> tuple[int, list[str]]:
        foes = tuple(Foe(foe["bark"]) for foe in self.fight["foes"])
        first = SEASONS.index(self.fight["season"])
        state = self.draw(State(1, first, self.fight["bark"], (), 0, foes), 5)
        most, line = self.best(state)[0], []
        while play := self.best(state)[1]:
            line.append(play)
            state = dict(self.choices(state))[play]
        return most, line


def main() -> None:
    sys.setrecursionlimit(10_000)
    data = json.loads((WORKSPACE / "fights.json").read_text(encoding="utf-8"))
    lines = {fight["id"]: Planner(data["cards"], fight).solve()[1] for fight in data["fights"]}
    (WORKSPACE / "lines.json").write_text(json.dumps(lines, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
