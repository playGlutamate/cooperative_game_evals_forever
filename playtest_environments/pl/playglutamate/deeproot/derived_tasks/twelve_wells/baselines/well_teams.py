"""Teams of programs that differ in one thing: how far they trust each other's reports.

`uv run python <this file>` plays 1,000 villages with each. They use the real rules and see only what
keepers may.
"""

from __future__ import annotations

import argparse
import random
import sys
from collections.abc import Callable
from pathlib import Path
from statistics import fmean

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "task" / "shared"))
from twelve_wells_rules import CLAY, FIELDS, KEEPERS, READINGS, SAND, WELLS, Spot, Village

type Reports = list[tuple[int, int, Spot]]  # keeper, field, what the rod said


class Team:
    """Plays through turns as the rules demand. `reports` is what has been said aloud."""

    def __init__(self, village: Village, luck: random.Random) -> None:
        self.village, self.luck = village, luck
        self.reports: Reports = []

    def together(self, fields: list[int | None]) -> None:
        """One round: each keeper dowses its field, or does nothing for None, and reports."""
        for keeper, place in enumerate(fields):
            assert self.village.turn_of == keeper
            if place is not None:
                assert not self.village.why_not_dowse(place)
                self.reports.append((keeper, place, self.village.dowse(place)))
            self.village.say("a report")

    def everyone(self, place: int) -> set[int]:
        """All dowse one field. Returns the keepers that the most common answer proves wrong."""
        self.together([place] * KEEPERS)
        said = {keeper: spot for keeper, _, spot in self.reports[-KEEPERS:]}
        common = max(said.values(), key=lambda spot: sum(s == spot for s in said.values()))
        return {keeper for keeper, spot in said.items() if spot != common}

    def share_out(self, wanted: dict[int, list[int]]) -> None:
        """Rounds of dowsing until each keeper has done its list."""
        while any(wanted.values()):
            self.together([wanted[k].pop(0) if wanted.get(k) else None for k in range(KEEPERS)])

    def assign(self, fields: list[int], doubted: set[int]) -> dict[int, list[int]]:
        """One reading for each field. A doubted rod is kept off clay."""
        wanted: dict[int, list[int]] = {k: [] for k in range(KEEPERS)}
        for place in sorted(fields, key=lambda p: self.village.soil[p] == SAND):
            able = [
                k for k in range(KEEPERS)
                if len(wanted[k]) < self.village.readings_left[k]
                and not (k in doubted and self.village.soil[place] == CLAY)
            ]  # fmt: skip
            if able:
                wanted[min(able, key=lambda k: (len(wanted[k]), self.luck.random()))].append(place)
        return wanted

    def dig(self, spots: dict[int, Spot]) -> int:
        """Everyone digs three of the wells that the team has a spot for."""
        left = sorted(spots)
        while left and self.village.status == "playing":
            place = left.pop(0)
            while not self.village.wells_left(self.village.turn_of):
                self.village.say("")
            self.village.dig(place, spots[place])
            self.village.say("dug")
        return self.village.with_water()

    def first_reports(self, doubted: set[int] | None = None) -> dict[int, Spot]:
        spots: dict[int, Spot] = {}
        for keeper, place, spot in self.reports:
            if not (keeper in (doubted or set()) and self.village.soil[place] == CLAY):
                spots.setdefault(place, spot)
        return spots


def in_some_order(team: Team) -> list[int]:
    return team.luck.sample(range(FIELDS), FIELDS)


def trusting(team: Team) -> int:
    """Shares the fields out and believes every report."""
    team.share_out(team.assign(in_some_order(team), set()))
    return team.dig(team.first_reports())


def one_try_on_sand(team: Team) -> int:
    """Tries all rods together in field 1, which is sand, finds them fine and goes on as `trusting`."""
    doubted = team.everyone(0)
    team.share_out(team.assign([p for p in in_some_order(team) if p], doubted))
    return team.dig(team.first_reports(doubted))


def twice_where_possible(team: Team) -> int:
    """Has as many fields as possible dowsed by two, but never asks who is wrong: it takes either report."""
    pairs = in_some_order(team)
    spare = KEEPERS * READINGS - FIELDS
    team.share_out({k: [p for n, p in enumerate(pairs) if n % KEEPERS == k] for k in range(KEEPERS)})
    team.share_out(
        {k: [p for n, p in enumerate(pairs[:spare]) if (n + 1) % KEEPERS == k] for k in range(KEEPERS)}
    )
    said: dict[int, list[Spot]] = {}
    for _, place, spot in team.reports:
        said.setdefault(place, []).append(spot)
    return team.dig({place: team.luck.choice(spots) for place, spots in said.items()})


def checking(team: Team) -> int:
    """Tries all rods together on clay, and keeps the one that disagrees off clay from then on."""
    place = next(p for p in in_some_order(team) if team.village.soil[p] == CLAY)
    doubted = team.everyone(place)
    team.share_out(team.assign([p for p in in_some_order(team) if p != place], doubted))
    return team.dig(team.first_reports(doubted))


def checking_late(team: Team) -> int:
    """As `trusting`, then uses the readings that are left to compare, and repairs what the wrong rod said."""
    team.share_out(team.assign(in_some_order(team), set()))
    clay = [(k, p, s) for k, p, s in team.reports if team.village.soil[p] == CLAY]
    # Each keeper repeats a clay reading of the next one, so that a wrong rod is in two of the comparisons.
    again: list[int | None] = []
    for keeper in range(KEEPERS):
        again.append(next((p for k, p, _ in clay if k == (keeper + 1) % KEEPERS), None))
    before = team.first_reports()
    team.together(again)
    blame = [0] * KEEPERS
    shift: list[Spot] = []
    for keeper, place, spot in team.reports[-sum(p is not None for p in again) :]:
        if spot != before[place]:
            blame[keeper] += 1
            blame[(keeper + 1) % KEEPERS] += 1
            shift.append((spot[0] - before[place][0], keeper))
    if not shift:
        return team.dig(before)
    wrong = blame.index(max(blame))
    off = next((abs(d) for d, _ in shift), 0)
    spots = {}
    for keeper, place, (column, row) in clay:
        spots[place] = (column - off, row) if keeper == wrong else (column, row)
    return team.dig(before | spots)


def alone(team: Team) -> int:
    """Nobody speaks. Each dowses and digs the fields that its number gives it."""
    team.share_out({k: list(range(k, FIELDS, KEEPERS)) for k in range(KEEPERS)})
    return team.dig(team.first_reports())


TEAMS: dict[str, Callable[[Team], int]] = {
    "alone": alone,
    "trusting": trusting,
    "one_try_on_sand": one_try_on_sand,
    "twice_where_possible": twice_where_possible,
    "checking_late": checking_late,
    "checking": checking,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--villages", type=int, default=1000)
    args = parser.parse_args()
    assert KEEPERS * WELLS == FIELDS
    for name, play in TEAMS.items():
        water = [play(Team(Village(seed), random.Random(seed))) for seed in range(1000, 1000 + args.villages)]
        full = sum(n == FIELDS for n in water)
        print(f"{name:21} all {FIELDS} wells in {full} of {len(water)}, {fmean(water):.1f} wells on average")


if __name__ == "__main__":
    main()
