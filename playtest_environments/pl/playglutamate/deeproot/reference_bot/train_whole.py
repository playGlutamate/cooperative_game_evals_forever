"""Trains a bot for the whole game, starting from dice: `uv run python -m core.cli train deeproot`.

`wishes.py` says what is learned and what is written by hand. A plan is a list of wishes with some amounts.
The average of two good lists is often a bad list, so plans are bred: every round keeps the best, and makes
new ones from them by adding a wish, moving one, dropping one or changing an amount. One change in three
follows from what the game refused: after "ingot needs 1 coal", a new plan may wish for coal.

How to move in the fight is shared by all plans. It is learned with the method of `train_live.py`, in rounds
of its own, once the plans wake the worm.

Everything goes into one folder: see TRAINING.md. Ctrl+C stops it, and the next start goes on after the last
finished round.
"""

from __future__ import annotations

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
from deeproot.blocks import MILESTONES  # noqa: E402
from deeproot.engine import MAX_STEPS, Game  # noqa: E402
from train import FIGHT, TRAINING_SEEDS, Numbers, Search, boss_damage  # noqa: E402
from train_live import Line, Trainer  # noqa: E402
from wishes import LIMITS, STOCKS, WISHES, Wisher, in_order  # noqa: E402

type Refusals = dict[str, dict[str, int]]

AMOUNTS = tuple(LIMITS)
NEW_THING = 0.25  # what a kind of thing that it never had before is worth. A milestone is worth 1
ROUNDS = 12
FAMILY = 6  # plans that begin with the same wishes are a family, and at most three of one are kept


@dataclass(frozen=True, slots=True)
class Settings:
    seed: int = 0
    crowd: int = 128  # plans in a round
    keep: int = 14  # plans that the next round is made from
    again: int = 20  # the best plans of a round play more worlds, because one world says little
    worlds: int = 6  # how many more
    fighters: int = 48  # in a round of fights
    fights: int = 10  # for each of them
    checks: int = 24
    tests: int = 200


QUICK = Settings(crowd=6, keep=2, again=3, worlds=1, fighters=3, fights=1, checks=2, tests=4)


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


def child(rng: random.Random, parents: Sequence[Numbers], refusals: Sequence[Refusals]) -> Numbers:
    """A changed copy of a good plan. One change in three comes from what the game refused its parent."""
    chosen = min(rng.randrange(len(parents)), rng.randrange(len(parents)))
    new, refused = dict(parents[chosen]), refusals[chosen]
    if rng.random() < 0.25:
        other = rng.choice(parents)
        new |= {n: other[n] for n in AMOUNTS if rng.random() < 0.5}
    order = in_order(new)
    for _ in range(rng.choice((1, 1, 2, 3, 5))):
        if refused and rng.random() < 0.35:
            order = heed(rng, new, order, refused)
            continue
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


def heed(rng: random.Random, plan: Numbers, order: list[str], refused: Refusals) -> list[str]:
    """The game said "ingot needs 1 coal". So wish for coal next to the ingot, or for more coal."""
    wish = rng.choice(sorted(refused))
    thing = rng.choice(sorted(refused[wish]))
    if thing not in WISHES or wish not in order:
        return order
    if thing in STOCKS and rng.random() < 0.5:
        low, high = LIMITS[f"much.{thing}"]
        wanted = refused[wish][thing] * rng.uniform(1, 6)
        plan[f"much.{thing}"] = round(min(high, max(low, wanted, plan[f"much.{thing}"])), 2)
    if thing not in order or rng.random() < 0.5:
        order = [w for w in order if w != thing]
        order.insert(order.index(wish) + rng.randint(0, 1), thing)
    return order


# --- What the other processes do --------------------------------------------------------------------------


def life(job: tuple[Numbers, int, int, int]) -> Line:
    """One game. It ends early when nothing new has happened for `stall` steps."""
    plan, seed, limit, stall = job
    game, bot = Game(seed), Wisher(plan)
    had: set[str] = set()
    before, progress = None, 0
    while game.status == "playing" and game.step_count < limit and game.step_count - progress <= stall:
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
        had.update(game.players[0].inventory, game.players[0].worn)
        now = (len(had), len(game.milestones), game.galls_left, int(boss_damage(game) * 10))
        if now != before:
            before, progress = now, game.step_count
    won, damage, reached = game.status == "won", boss_damage(game), len(game.milestones)
    score = reached + NEW_THING * len(had) + (4 - game.galls_left) / 4 + damage + 2 * won
    score -= progress / MAX_STEPS + 0.5 * (game.status == "lost")
    return {
        "score": score,
        "won": won,
        "reached": reached,
        "damage": damage,
        "progress": progress,
        "below": "rootworld" in game.milestones,
        "refusals": bot.refusals,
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
    course, shown = "whole", "best plan"

    def first_look(self) -> None:
        t = self.t
        plans = [dice(t.rng) for _ in range(self.s.crowd)]
        t.numbers = plans[0]
        t.more = {
            "plans": plans,
            "limit": 600,  # steps in a game. It grows as the plans get further
            "moves": dict.fromkeys(FIGHT, 0.0),
            "spread": dict.fromkeys(FIGHT, 1.0),
            "since": 0,  # rounds since the last round of fights
            "below": False,  # whether the best plan gets to the Rootworld, so that a round of fights is due
        }
        super().first_look()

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
        self.close(number, "fight", seeds, scores, kept, t.numbers | more["moves"])

    def round_of_games(self) -> None:
        t, s, more, number = self.t, self.s, self.t.more, self.t.round + 1
        plans, limit = more["plans"], more["limit"]
        # A game ends when nothing new has happened for so many steps. Later in the game, things take longer.
        stall = min(1500, max(500, limit // 4))
        seeds = t.rng.sample(TRAINING_SEEDS, 1 + s.worlds)
        measured = self.pool.imap(life, [(plan, seeds[0], limit, stall) for plan in plans])
        games: list[list[Line]] = []
        for i in range(len(plans)):
            games.append([measured.next(timeout=24 * 3600)])
            t.add(self.head(number, "whole game", i) | summary(games[i]))
        # One world says little, so the best play the others too. Only these can be kept.
        best = sorted(range(len(plans)), key=lambda i: -games[i][0]["score"])[: s.again]
        measured = self.pool.imap(life, [(plans[i], seed, limit, stall) for i in best for seed in seeds[1:]])
        for i in best:
            games[i] += [measured.next(timeout=24 * 3600) for _ in seeds[1:]]
            t.add(self.head(number, "whole game", i) | summary(games[i]))
        scores = [float(summary(some)["score"]) for some in games]
        kept: list[int] = []
        families: list[list[str]] = []
        for i in sorted(best, key=lambda i: -scores[i]):
            family = in_order(plans[i])[:FAMILY]
            if len(kept) < s.keep and families.count(family) < 3:
                kept.append(i)
                families.append(family)
        far = sorted(game["progress"] for i in best for game in games[i])
        more["limit"] = min(9000, max(limit, int(2.2 * far[len(far) * 9 // 10])))
        more["since"] += 1
        if more["since"] >= 2 and statistics.fmean(game["below"] for game in games[kept[0]]) > 0.4:
            more["below"], more["since"] = True, 0
        parents = [plans[i] for i in kept]
        refusals = [
            {wish: what for game in games[i] for wish, what in game["refusals"].items()} for i in kept
        ]
        new = [child(t.rng, parents, refusals) for _ in range(s.crowd - len(parents))]
        more["plans"] = parents + new
        self.close(number, "whole game", seeds, scores, kept, parents[0])

    @staticmethod
    def head(number: int, stage: str, member: int) -> Line:
        return {"kind": "member", "round": number, "stage": stage, "member": member}

    def close(
        self, number: int, stage: str, seeds: list[int], scores: list[float], kept: list[int], now: Numbers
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
            "best": scores[kept[0]],
            "mean": round(statistics.fmean(scores), 4),
            "numbers": now,
            "spread": {name: round(statistics.pstdev(plan[name] for plan in plans), 3) for name in now},
            "plan": in_order(now),
        }
        self.finish(line | self.look())


def main() -> None:
    train_live.start(__doc__, WholeTrainer, Settings, QUICK, ROUNDS)


if __name__ == "__main__":
    main()
