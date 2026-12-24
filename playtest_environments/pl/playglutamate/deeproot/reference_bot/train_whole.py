"""Trains a bot for the whole game, starting from dice: `uv run python -m core.cli train deeproot`.

`wishes.py` says what is learned and what is written by hand. A plan is a list of wishes with some amounts.
The average of two good lists is often a bad list, so plans are bred: every round keeps the best, and makes
new ones from them by adding a wish, moving one, dropping one or changing an amount with dice.

A new plan first has one life to learn from. Whenever its bot gives up a wish, it heeds what the game said:
after "ingot needs 1 coal" it wishes for coal before the ingot. The plan that it ends with is then tested in
other worlds, where it stays as it is.

How to move in the fight is shared by all plans. It is learned with the method of `train_live.py`, in rounds
of its own, once the plans wake the worm.

Everything goes into one folder: see TRAINING.md. Ctrl+C stops it, and the next start goes on after the last
finished round.
"""

from __future__ import annotations

import math
import pickle
import random
import statistics
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(HERE), str(HERE.parent / "environment"), str(REPOSITORY)]

import train_live  # noqa: E402
from bot import Act  # noqa: E402
from deeproot.blocks import MILESTONES  # noqa: E402
from deeproot.engine import MAX_STEPS, Game  # noqa: E402
from moments import Firsts, Watch, Way  # noqa: E402
from train import FIGHT, TRAINING_SEEDS, Numbers, Search, boss_damage  # noqa: E402
from train_live import Line, Trainer  # noqa: E402
from wishes import LIMITS, STOCKS, WISHES, Wisher, in_order  # noqa: E402

AMOUNTS = tuple(LIMITS)
NEW_THING = 0.25  # what a kind of thing that it never had before is worth. A milestone is worth 1
ROUNDS = 30  # 14 to 19 minutes on four cores, and most milestones within the first five
FAMILY = 6  # plans that begin with the same wishes are a family, and at most three of one are kept


@dataclass(frozen=True, slots=True)
class Settings:
    seed: int = 0
    crowd: int = 128  # plans in a round
    keep: int = 12  # plans that the next round is made from
    again: int = (
        16  # the best new plans of a round play more worlds, because one says little. So do the kept ones
    )
    worlds: int = 5  # how many more
    fighters: int = 48  # in a round of fights
    fights: int = 10  # for each of them
    checks: int = 24
    tests: int = 200


QUICK = Settings(crowd=6, keep=2, again=2, worlds=1, fighters=3, fights=1, checks=2, tests=4)


# --- Plans ------------------------------------------------------------------------------------------------


def with_wishes(plan: Numbers, order: Sequence[str]) -> Numbers:
    urgency = {f"wish.{w}": 0.0 for w in WISHES}
    urgency |= {f"wish.{w}": float(len(order) - i) for i, w in enumerate(order)}
    return plan | urgency


def dice(rng: random.Random) -> Numbers:
    """A plan that knows nothing: half of the wishes in any order, any amounts, and no idea of the fight."""
    order = [w for w in WISHES if rng.random() < 0.5]
    rng.shuffle(order)
    amounts = {n: round(rng.uniform(*LIMITS[n]), 2) for n in AMOUNTS}
    return with_wishes(amounts | dict.fromkeys(FIGHT, 0.0), order)


def child(rng: random.Random, parents: Sequence[Numbers]) -> Numbers:
    """A copy of a good plan with a few changes made with dice."""
    new = dict(parents[min(rng.randrange(len(parents)), rng.randrange(len(parents)))])
    if rng.random() < 0.25:
        other = rng.choice(parents)
        new |= {n: other[n] for n in AMOUNTS if rng.random() < 0.5}
    order = in_order(new)
    for _ in range(rng.choice((1, 1, 2, 3, 5))):
        dice, missing = rng.random(), [w for w in WISHES if w not in order]
        if dice < 0.3 and missing:
            at = len(order) if rng.random() < 0.5 else rng.randint(0, len(order))
            order.insert(at, rng.choice(missing))
        elif dice < 0.6 and order:
            wish = order.pop(rng.randrange(len(order)))
            order.insert(rng.randint(0, len(order)), wish)
        elif dice < 0.7 and order:
            order.pop(rng.randrange(len(order)))
        else:
            name = rng.choice(AMOUNTS)
            low, high = LIMITS[name]
            near = min(high, max(low, rng.gauss(new[name], (high - low) / 8)))
            new[name] = round(rng.uniform(low, high) if rng.random() < 0.5 else near, 2)
    return with_wishes(new, order)


def heed(rng: random.Random, plan: Numbers, wish: str, missing: dict[str, int]) -> Numbers:
    """Learns from a wish given up. "ingot needs 1 coal": wish for coal before the ingot, or for more."""
    order, new = in_order(plan), dict(plan)
    thing = rng.choice(sorted(missing))
    if thing == "food":  # it ran out of food: wish for it somewhere, for more of it, or eat sooner
        name = rng.choice(("wish", "much.food", "eat_at"))
        if name == "wish" or "food" not in order:
            order = [w for w in order if w != "food"]
            order.insert(rng.randint(0, len(order)), "food")
        else:
            new[name] = round(rng.uniform(plan[name], LIMITS[name][1]), 2)
    elif thing == "mine_depth":  # a long search in vain: look at another depth
        new[thing] = round(rng.uniform(*LIMITS[thing]), 2)
    elif thing in WISHES and wish in order:
        if thing not in order or order.index(thing) > order.index(wish):
            order = [w for w in order if w != thing]
            order.insert(order.index(wish), thing)
        elif thing in STOCKS:
            low, high = LIMITS[f"much.{thing}"]
            wanted = max(plan[f"much.{thing}"], missing[thing] * rng.uniform(1, 6))
            new[f"much.{thing}"] = round(min(high, max(low, wanted)), 2)
    return with_wishes(new, order)


class Learner(Wisher):
    """Changes its plan while it lives, whenever it has to give up a wish."""

    def __init__(self, plan: Numbers, rng: random.Random) -> None:
        super().__init__(plan)
        self.rng, self.hungry = rng, 0

    def heed(self, wish: str) -> None:
        self.p = heed(self.rng, self.p, wish, self.refusals.pop(wish))
        self.order = in_order(self.p)

    def give_up(self, wish: str) -> None:
        super().give_up(wish)
        if wish in self.refusals:
            self.heed(wish)

    def plan(self) -> Act | None:
        if self.o["food"] == 0 and self.step >= self.hungry:
            self.refusals["to live"], self.hungry = {"food": 1}, self.step + 100
            self.heed("to live")
        return super().plan()


# --- What the other processes do --------------------------------------------------------------------------


def life(job: tuple[Numbers, int, int, int], watch: Watch | None = None) -> Line:
    """One game with a plan as it is. It ends early when nothing new has happened for `stall` steps."""
    plan, seed, limit, stall = job
    return live(Wisher(plan), seed, limit, stall, watch)


def lesson(job: tuple[Numbers, int, int, int, int], watch: Watch | None = None) -> tuple[Line, Numbers]:
    """One game in which the bot may change its plan, and the plan that it ends with."""
    plan, seed, limit, stall, chance = job
    bot = Learner(plan, random.Random(chance))
    return live(bot, seed, limit, stall, watch), {name: bot.p[name] for name in plan}


def live(bot: Wisher, seed: int, limit: int, stall: int, watch: Watch | None = None) -> Line:
    game = Game(seed)
    way = Way(game)
    if watch:
        watch(game)
    had: set[str] = set()
    before, progress = None, 0
    while game.status == "playing" and game.step_count < limit and game.step_count - progress <= stall:
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
        had.update(game.players[0].inventory, game.players[0].worn)
        now = (len(had), len(game.milestones), game.galls_left, int(boss_damage(game) * 10))
        if now != before:
            before, progress = now, game.step_count
        way.step()
        if watch and watch(game):
            break
    won, damage, reached = game.status == "won", boss_damage(game), len(game.milestones)
    score = reached + NEW_THING * len(had) + (4 - game.galls_left) / 4 + damage + 2 * won
    score -= progress / MAX_STEPS + (game.status == "lost")
    return {
        "score": score,
        "won": won,
        "reached": reached,
        "damage": damage,
        "progress": progress,
        "below": "rootworld" in game.milestones,
        "milestones": list(game.milestones),
        "life": way.told(),
    }


def opening(job: tuple[Numbers, int]) -> bytes | None:
    """A game and the bot's memory of it when the worm wakes. None if the bot does not get that far."""
    plan, seed = job
    game, bot = Game(seed), Wisher(plan)
    while game.status == "playing" and game.step_count < 6000:
        if game.boss:
            return pickle.dumps((game.to_json(), bot))
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
    return None


def fight(job: tuple[Numbers, Sequence[bytes]]) -> Line:
    """One way to move, in the fights of a round."""
    moves, saved = job
    results = [train_live.fight(moves, one) for one in saved]
    return {
        "games": len(results),
        "wins": sum(won for _, won, _, _ in results),
        "score": round(statistics.fmean(score for score, _, _, _ in results), 4),
        "damage": round(statistics.fmean(damage for _, _, damage, _ in results), 3),
    }


def summary(games: Sequence[Line]) -> Line:
    return {
        "games": len(games),
        "wins": sum(g["won"] for g in games),
        "score": round(statistics.fmean(g["score"] for g in games), 4),
        "damage": round(statistics.fmean(g["damage"] for g in games), 3),
        "reached": [sum(g["reached"] > i for g in games) for i in range(len(MILESTONES))],
    }


# --- The training -----------------------------------------------------------------------------------------


class WholeTrainer(Trainer):
    learns = (
        "It learns the whole plan, starting from dice: what to wish for, in which order and how much of it, "
        "when to eat, to hide and to rest, and how to move in the fight with the worm. "
        "How to do a single thing, such as finding a way or felling a tree, is written by hand."
    )
    course, shown, enough = "whole", "best plan", ROUNDS

    def first_look(self) -> None:
        t = self.t
        plans = [dice(t.rng) for _ in range(self.s.crowd)]
        t.numbers = plans[0]
        t.more = {
            "plans": plans,
            "records": [],  # of those that were kept from the round before, which are the first plans
            "limit": 600,  # steps in a game. It grows as the plans get further
            "moves": dict.fromkeys(FIGHT, 0.0),
            "spread": dict.fromkeys(FIGHT, 1.0),
            "since": 0,  # rounds since the last round of fights
            "below": False,  # whether the best plan gets to the Rootworld, so that a round of fights is due
        }
        super().first_look()

    def first_times(self, lives: Sequence[tuple[tuple[Numbers, int], Line]]) -> None:
        firsts = Firsts(self)
        for job, game in lives:
            firsts.look(train_live.checked, job, game, self.t.round, None)
        firsts.tell()

    def untrained(self) -> Line:
        return super().untrained() | {"plan": in_order(self.t.numbers)}

    def one_round(self) -> None:
        if self.t.more["below"]:
            saved = self.openings_of(self.t.numbers)
            if saved is not None:
                return self.round_of_fights(*saved)
        return self.round_of_games()

    def openings_of(self, plan: Numbers) -> tuple[list[int], list[bytes]] | None:
        """Fights that this plan gets to, or None if it seldom does."""
        seeds = self.t.rng.sample(TRAINING_SEEDS, 3 * self.s.fights)
        found = self.all(opening, [(plan, seed) for seed in seeds])
        both = [(seed, one) for seed, one in zip(seeds, found, strict=True) if one][: self.s.fights]
        self.t.more["below"] = False
        if len(both) < max(1, self.s.fights // 2):
            return None
        return [seed for seed, _ in both], [one for _, one in both]

    def round_of_fights(self, seeds: list[int], saved: list[bytes]) -> None:
        t, more, number = self.t, self.t.more, self.t.round + 1
        search = Search(more["moves"], dict.fromkeys(FIGHT, 1.0), t.rng)
        search.spread = dict(more["spread"])
        tried = search.ask(self.s.fighters)
        measured = self.pool.imap(fight, [(moves, saved) for moves in tried])
        scores = []
        for i in range(len(tried)):
            t.add(self.head(number, "fight", i) | measured.next(timeout=24 * 3600))
            scores.append(t.lines[-1]["score"])
        kept = sorted(range(len(tried)), key=lambda i: -scores[i])[: max(2, len(tried) // 5)]
        if max(scores) > min(scores):
            search.tell(tried, scores, len(kept))
            more["moves"], more["spread"] = dict(search.centre), search.spread
            more["plans"] = [plan | search.centre for plan in more["plans"]]
        else:  # nobody hurt the worm, so there was nothing to learn. Try again much later
            more["since"] = -6
        self.close(number, "fight", seeds, dict(enumerate(scores)), kept, t.numbers | more["moves"])

    def round_of_games(self) -> None:
        t, s, more, number = self.t, self.s, self.t.more, self.t.round + 1
        plans, limit = more["plans"], more["limit"]
        # A game ends when nothing new has happened for so many steps. Later in the game, things take longer.
        stall = min(1500, max(500, limit // 4))
        seeds = t.rng.sample(TRAINING_SEEDS, 1 + s.worlds)
        old = len(more["records"])
        # The new plans have one game to learn from. What they have learned by its end is their plan.
        jobs = [(plan, seeds[0], limit, stall, t.rng.getrandbits(32)) for plan in plans[old:]]
        lessons = self.pool.imap(lesson, jobs)
        first: dict[int, float] = {}
        firsts = Firsts(self)
        for i in range(old, len(plans)):
            game, plans[i] = lessons.next(timeout=24 * 3600)
            t.add(self.head(number, "whole game", i) | summary([game]) | {"life": game["life"]})
            firsts.look(lesson, jobs[i - old], game, number, i)
            first[i] = game["score"]
        # The best of them, and the old ones, now play the same other worlds, with fixed plans.
        best = [*range(old), *sorted(first, key=lambda i: -first[i])[: s.again]]
        measured = self.pool.imap(life, [(plans[i], seed, limit, stall) for i in best for seed in seeds[1:]])
        firsts.tell()  # the helpers make these films before they play on, so nobody waits for long
        games: dict[int, list[Line]] = {}
        for i in best:
            games[i] = [measured.next(timeout=24 * 3600) for _ in seeds[1:]]
            t.add(self.head(number, "whole game", i) | summary(games[i]))
            for seed, game in zip(seeds[1:], games[i], strict=True):
                firsts.look(life, (plans[i], seed, limit, stall), game, number, i)
        firsts.tell()
        scores = first | {i: float(summary(games[i])["score"]) for i in best}
        kept: list[int] = []
        families: list[list[str]] = []
        for i in sorted(best, key=lambda i: (-round(scores[i], 1), -i)):
            family = in_order(plans[i])[:FAMILY]
            # Among equals the newest is kept: a wish that is no use yet may be the way to the next one.
            if len(kept) < s.keep and families.count(family) < 3:
                kept.append(i)
                families.append(family)
        records = self.records(best, scores)
        # The bot of this round is the one with the best record, not the luckiest in these few worlds.
        kept.sort(key=lambda i: records[i][0] / records[i][1] - 1 / math.sqrt(records[i][1]), reverse=True)
        more["records"] = [records[i] for i in kept]
        far = sorted(game["progress"] for i in best for game in games[i])
        more["limit"] = min(9000, max(limit, int(2.2 * far[len(far) * 9 // 10])))
        more["since"] += 1
        if more["since"] >= 2 and statistics.fmean(game["below"] for game in games[kept[0]]) > 0.4:
            more["below"], more["since"] = True, 0
        parents = [plans[i] for i in kept]
        more["plans"] = parents + [child(t.rng, parents) for _ in range(s.crowd - len(parents))]
        self.close(number, "whole game", seeds, scores, kept, parents[0])

    def records(self, best: Sequence[int], scores: dict[int, float]) -> dict[int, tuple[float, float]]:
        """How much better than the others each plan was, summed over its worlds, and the number of those.

        Worlds differ, so only plans that played the same ones are compared. Older rounds count less.
        """
        worlds, old = self.s.worlds, self.t.more["records"]
        usual = statistics.fmean(scores[i] for i in (range(len(old)) if old else best))
        records = {}
        for i in best:
            total, count = old[i] if i < len(old) else (0.0, 0.0)
            records[i] = (0.8 * total + worlds * (scores[i] - usual), 0.8 * count + worlds)
        return records

    @staticmethod
    def head(number: int, stage: str, member: int) -> Line:
        return {"kind": "member", "round": number, "stage": stage, "member": member}

    def close(
        self,
        number: int,
        stage: str,
        seeds: list[int],
        scores: dict[int, float],
        kept: list[int],
        now: Numbers,
    ) -> None:
        self.t.round, self.t.numbers = number, now
        plans = self.t.more["plans"][: self.s.keep]
        line = {
            "kind": "round",
            "round": number,
            "stage": stage,
            "seeds": seeds,
            "kept": kept,
            "best_member": kept[0],
            "best": max(scores.values()),
            "mean": round(statistics.fmean(scores.values()), 4),
            "numbers": now,
            "spread": {name: round(statistics.pstdev(plan[name] for plan in plans), 3) for name in now},
            "plan": in_order(now),
        }
        self.finish(line | self.look())


def main() -> None:
    train_live.start(__doc__, WholeTrainer, Settings, QUICK, ROUNDS)


if __name__ == "__main__":
    main()
