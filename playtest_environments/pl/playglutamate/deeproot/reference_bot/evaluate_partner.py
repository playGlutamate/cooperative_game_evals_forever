"""How good is the partner beside people of different skill? `python <path to this file> --games 40`.

The people are scripts: the plan of our own bot, with mistakes. They are no measure of real people.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from bot import DIRECTION, SIDES, WORM, Act, Bot, Observation, Y  # noqa: E402
from pair import Knowing, untrained  # noqa: E402
from partner import Partner  # noqa: E402
from train_pair import MAX_STEPS, Game  # noqa: E402

SEEDS = range(23000, 24000)  # nothing was trained or tested on these
# How often each kind of person does something without use instead, and whether they dodge the worm.
PEOPLE = {"skilful": (0.0, True), "ordinary": (0.25, False), "clumsy": (0.5, False)}


class Alone(Bot):
    """The same people without a partner, in a world for one."""

    def __init__(self, seed: int, slips: float, *, dodges: bool) -> None:
        super().__init__(untrained())
        self.rng, self.slips, self.dodges = random.Random(seed), slips, dodges

    def act(self, observation: Observation) -> Act:
        return slip(self, super().act(observation))

    def fight(self) -> Act | None:
        head = next(m for m in self.o["mobs"] if m["kind"] == "gnaw")
        if self.dodges and head["act"] != "stunned":
            return super().fight()
        return Knowing.close_in(self, head)  # type: ignore[arg-type]


def slip(person: Any, act: Act) -> Act:
    """What was meant, or now and then a step to nowhere or a moment lost."""
    if person.rng.random() >= person.slips:
        return act
    sides = [s for s in SIDES if (person.landing(person.me + s) or 0) >= person.me - 2 * Y]
    if sides and person.rng.random() < 0.5:
        return {"name": "move", "args": {"dir": DIRECTION[person.rng.choice(sides)]}}
    return {"name": "wait"}


class Person(Knowing):
    """Plays the whole game, with mistakes. In the fight they have the sword or the root."""

    def __init__(self, seed: int, slips: float, *, dodges: bool, part: str) -> None:
        super().__init__(untrained())
        self.sword = part == "sword"
        self.rng, self.slips, self.dodges = random.Random(seed), slips, dodges

    def act(self, observation: Observation) -> Act:
        return slip(self, super().act(observation))

    def holding(self) -> bool:
        return not self.sword

    def dodge(self, role: str) -> Act | None:
        return super().dodge(role) if self.dodges else {"name": "wait"}

    def descend(self) -> Act | None:
        """Does what the page asks for: waits until both wear iron, and wakes the worm when both are ready."""
        if "armour" not in self.o["milestones"]:
            return self.rest()
        if "rootworld" in self.o["milestones"] and self.o["galls_left"] == 1:
            partner = self.o["partners"][0]
            ready = partner["said"].startswith("root") and min(self.o["health"], partner["health"]) >= 17
            if not ready:  # the partner says when it stands at the heartroot
                return self.rest()
        return super().descend()

    def words(self, *, holds: bool) -> str:
        return "yours" if self.sword else "mine"

    def called(self) -> bool:
        return self.o["partners"][0]["said"] == "now" and not self.o["slipped"]

    def sees_a_chance(self, head: dict[str, Any]) -> bool:
        return False

    def fight(self) -> Act | None:
        if not self.sword:
            return self.share()
        head = next(m for m in self.o["mobs"] if m["kind"] in WORM and m["kind"] == "gnaw")
        return self.dodge("strike") if self.dodges and head["act"] != "stunned" else self.close_in(head)


def play(job: tuple[str, str, int]) -> dict[str, Any]:
    kind, part, seed = job
    slips, dodges = PEOPLE[kind]
    game, partner = Game(seed, 1 if part == "alone" else 2), Partner()
    person = (
        Alone(seed, slips, dodges=dodges)
        if part == "alone"
        else Person(seed, slips, dodges=dodges, part=part)
    )
    apart, slow = [0], 0.0
    while game.status == "playing" and game.step_count < MAX_STEPS:
        act = person.act(game.observe(0))
        game.step(act["name"], act.get("args"), 0)
        if part == "alone":
            continue
        begin = time.perf_counter()
        act = partner.act(game.observe(1))
        slow = max(slow, time.perf_counter() - begin)
        game.step(act["name"], act.get("args"), 1)
        apart.append(partner.gap()[0])
    death = next((e for e in game.events if e["kind"] == "death"), {})
    return {
        "won": game.status == "won",
        "steps": game.step_count,
        "worm": "boss_down" in game.latched,
        "milestones": len(game.milestones),
        "end": f"{'partner' if death.get('player') else 'person'} to {death.get('by')}",
        "apart": statistics.median(apart),
        "slowest": slow,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--first", type=int, default=SEEDS[0])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    seeds = range(args.first, args.first + args.games)
    results: dict[str, Any] = {"seeds": [seeds[0], seeds[-1]], "games": len(seeds), "people": {}}
    with Pool() as pool:
        for kind in PEOPLE:
            rows = results["people"][kind] = {}
            for part in ("alone", "sword", "root"):
                played = pool.map(play, [(kind, part, seed) for seed in seeds], chunksize=1)
                ends = [p["end"] for p in played if not p["won"]]
                rows[part] = {
                    "wins": sum(p["won"] for p in played),
                    "mean_milestones": round(statistics.fmean(p["milestones"] for p in played), 2),
                    "median_steps_of_wins": statistics.median(
                        [p["steps"] for p in played if p["won"]] or [0]
                    ),
                    "median_blocks_apart": statistics.median(p["apart"] for p in played),
                    "ends": {end: ends.count(end) for end in sorted(set(ends))},
                }
                print(
                    kind,
                    part,
                    json.dumps(rows[part]),
                    round(max(p["slowest"] for p in played), 3),
                    flush=True,
                )
    if args.out:
        args.out.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
