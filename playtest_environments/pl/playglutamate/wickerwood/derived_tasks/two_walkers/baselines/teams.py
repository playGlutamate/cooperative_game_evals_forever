"""Teams that play in the same way and differ only in what they tell each other. The README has results."""

from __future__ import annotations

import argparse
import itertools
import random
import sys
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
TASK = HERE.parent / "task"
sys.path[:0] = [str(TASK / "shared"), str(TASK.parents[2] / "environment")]

from two_walkers_rules import FIGHTS, FOES, KEEPER, LOOKOUT, PLAYS, SEASONS, Play, Team  # noqa: E402

# What each team shares in every round: the blows, and the season. These need no words: they just know.
TEAMS = {
    "silent": (False, False),
    "only blows": (True, False),
    "only season": (False, True),
    "everything": (True, True),
}


def wordy(team: Team) -> str:
    if team.stage == "speak":
        return ", ".join(f"{team.foes[i].name} {team.foes[i].blow}" for i in team.standing())
    return f"The season is {team.season}"


def short(team: Team) -> str:
    if team.stage == "speak":
        return " ".join(str(team.foes[i].blow) for i in team.standing())
    return team.season[:2]


# These say it in the messages that the rules allow, until their characters are used up.
TALKERS = {"wordy": wordy, "short": short}


def choices(team: Team) -> Iterator[tuple[Play, ...]]:
    """Every way to play up to two cards of the hand."""
    single = list(itertools.product(range(len(team.hands[team.turn_of])), team.standing()))
    for count in range(PLAYS + 1):
        yield from (c for c in itertools.combinations(single, count) if len({card for card, _ in c}) == count)


def keep(team: Team, *, blows: bool) -> tuple[Play, ...]:
    """Let as little through as can be expected, and do not waste wards."""
    possible = [(f.blow,) if blows else FOES[f.name][1] for f in team.foes]

    def cost(plays: tuple[Play, ...]) -> float:
        wards = [0] * len(team.foes)
        for card, foe in plays:
            wards[foe] += int(str(team.hands[KEEPER][card]))
        through = sum(mean(max(0, blow - wards[i]) for blow in possible[i]) for i in team.standing())
        return through + 0.15 * sum(wards)

    return min(choices(team), key=cost)


def strike(team: Team, *, season: bool) -> tuple[Play, ...]:
    """Take off as much bark as can be expected. A foe that falls is worth what it would have done."""
    truth = team.season

    def worth(plays: tuple[Play, ...]) -> float:
        total = 0.0
        for possible in (truth,) if season else SEASONS:
            team.season = possible
            off = [0] * len(team.foes)
            for card, foe in plays:
                off[foe] += team.hit(team.hands[LOOKOUT][card])
            for i in team.standing():
                foe = team.foes[i]
                total += min(off[i], foe.bark) + (12 + foe.blow if off[i] >= foe.bark else 0)
                total -= 0.05 * max(0, off[i] - foe.bark)
        team.season = truth
        return total / (1 if season else len(SEASONS)) - 1.5 * len(plays)

    return max(choices(team), key=worth)


def play(name: str, seed: int) -> Team:
    team, rng = Team(seed), random.Random(seed)
    knows = [name == "alone, knowing all"] * 2
    if name in TEAMS:
        blows, season = TEAMS[name]
        knows = [season, blows]
    while team.status == "playing":
        who, message = team.turn_of, ""
        if name in TALKERS and team.stage != "lookout":
            message = TALKERS[name](team)
            # Who has run out says nothing, and the other has to guess.
            knows[1 - who] = not team.why_not_say(message)
            message = message if knows[1 - who] else ""
        if team.stage == "speak":
            team.speak(message)
        elif name == "random":
            team.play(list(rng.choice(list(choices(team)))))
        elif who == KEEPER:
            team.play([] if name.startswith("alone") else list(keep(team, blows=knows[KEEPER])), message)
        else:
            team.play(list(strike(team, season=knows[LOOKOUT])))
    return team


NAMES = ("random", "alone, knowing all", *TEAMS, *TALKERS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", default="1-200", help="first-last")
    args = parser.parse_args()
    first, last = map(int, args.seeds.split("-"))
    print(f"seeds {first} to {last}, {len(FIGHTS)} fights")
    for name in NAMES:
        teams = [play(name, seed) for seed in range(first, last + 1)]
        won = sum(team.status == "won" for team in teams)
        fights = Counter(team.fight for team in teams)
        spread = " ".join(f"{n}:{c}" for n, c in sorted(fights.items()))
        print(
            f"{name:19} won {won} of {len(teams)}, fights won {mean(t.fight for t in teams):.2f} on average, "
            f"{mean(t.round for t in teams):.0f} rounds   {spread}"
        )


if __name__ == "__main__":
    main()
