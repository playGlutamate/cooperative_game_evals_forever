"""Trains the fight on this machine while you watch: `uv run python -m core.cli train deeproot --only fight`.

The plan of the bot is written by hand. What it learns is how to move in the fight with the worm, about
which it knows nothing at first, and after round 8 also the numbers of its plan. The method is the one of
`train.py`, in smaller steps.

Everything goes into one folder, and TRAINING.md beside this file says what is in it. Stop with Ctrl+C
whenever you like: the next start goes on after the last finished round, and ends where it would have
ended without the stop.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import math
import multiprocessing
import os
import pickle
import random
import shlex
import signal
import statistics
import sys
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(HERE), str(HERE.parent / "environment"), str(REPOSITORY)]

from bot import DEFAULTS, Bot  # noqa: E402
from deeproot.__main__ import write_film  # noqa: E402
from deeproot.blocks import MILESTONES  # noqa: E402
from deeproot.engine import MAX_STEPS, Game  # noqa: E402
from deeproot.film import Recorder  # noqa: E402
from moments import Watch  # noqa: E402
from train import (  # noqa: E402
    CURVE_SEEDS,
    FIGHT,
    FIGHT_STEPS,
    RANGES,
    TEST_SEEDS,
    TRAINING_SEEDS,
    Numbers,
    Search,
    boss_damage,
    play_on,
)
from wishes import Wisher  # noqa: E402

SCHEMA = "deeproot-training/1"
FILM_SEED = 4242  # chosen before anybody had seen it played
FIGHT_ROUNDS = 8  # after these, whole games
# Where the search over all numbers begins. By then the fight is learned, so it changes little.
WIDE = {n: (high - low) / 6 for n, (low, high) in RANGES.items()} | dict.fromkeys(FIGHT, 0.2)

type Line = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Settings:
    """Written into the folder at the first start. Going on uses these, whatever the defaults are by then."""

    seed: int = 0
    crowd: int = 48  # members of the population
    keep: int = 10  # how many of them the next round is built on
    fights: int = 12  # for each member in a round of fights
    games: int = 8  # for each member in a round of whole games
    checks: int = 24  # worlds to look at after each round
    tests: int = 200  # worlds for the number at the end


QUICK = Settings(crowd=6, keep=2, fights=2, games=1, checks=4, tests=8)


# --- What the other processes do --------------------------------------------------------------------------


STUCK = 1500  # a game of a check, of the test or of a film ends when nothing new has happened for so long


def bot_for(numbers: Numbers | None) -> Bot:
    """The numbers say which bot they are for: the one that wishes, or the one with the plan by hand."""
    return Wisher(numbers) if numbers and "wish.log" in numbers else Bot(numbers)


def moves(numbers: Numbers, seed: int, watch: Watch | None = None) -> Iterator[Game]:
    """A whole game, step by step. `watch` also sees it before the first step."""
    game, bot = Game(seed), bot_for(numbers)
    if watch:
        watch(game)
    before, progress = None, 0
    while game.status == "playing" and game.step_count - progress <= STUCK:
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
        me = game.players[0]
        now = (*sorted({*me.inventory, *me.worn}), len(game.milestones), game.galls_left, boss_damage(game))
        if now != before:
            before, progress = now, game.step_count
        yield game
        if watch and watch(game):
            return


def checked(job: tuple[Numbers, int], watch: Watch | None = None) -> Line:
    """A whole game of the bot as it is."""
    for game in moves(*job, watch):  # noqa: B007 - the last one counts
        pass
    return {"won": game.status == "won", "milestones": list(game.milestones)}


def played(job: tuple[Numbers, int]) -> tuple[bool, int]:
    """Won, milestones."""
    game = checked(job)
    return game["won"], len(game["milestones"])


def ignore_ctrl_c() -> None:
    """The first process hears it, and ends the others."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def opening(job: tuple[Numbers, int]) -> bytes | None:
    """A game and the bot's memory of it when the worm wakes. None if the bot does not get that far."""
    numbers, seed = job
    game, bot = Game(seed), Bot(numbers)
    while game.status == "playing" and game.step_count < 5000:
        if game.boss:
            return pickle.dumps((game.to_json(), bot))
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
    return None


type Result = tuple[float, bool, float, int]  # score, won, share of the worm's health taken, milestones


def fight(numbers: Numbers, saved: bytes) -> Result:
    """The score is that of `train.fight`."""
    state, bot = pickle.loads(saved)  # made by `opening` a moment ago
    game = Game.from_json(state)
    bot.p.update(numbers)
    limit = game.step_count + FIGHT_STEPS
    while game.status == "playing" and game.step_count < limit and "boss_down" not in game.latched:
        action = bot.act(game.observe())
        game.step(action["name"], action.get("args"))
    won, damage = "boss_down" in game.latched, boss_damage(game)
    return damage + won * (1 + 0.5 * game.players[0].health / 20), won, damage, len(game.milestones)


def one_game(numbers: Numbers, seed: int) -> Result:
    """The score is that of `train.whole_game`."""
    game, bot = Game(seed), Bot(numbers)
    play_on(game, bot, MAX_STEPS)
    won, damage, reached = game.status == "won", boss_damage(game), len(game.milestones)
    score = reached + (4 - game.galls_left) / 4 + damage + 2 * won - game.step_count / MAX_STEPS
    return score, won, damage, reached


def member(job: tuple[Numbers, Sequence[bytes | int]]) -> Line:
    """One member of the population, in all the worlds of the round."""
    numbers, worlds = job
    results = [one_game(numbers, w) if isinstance(w, int) else fight(numbers, w) for w in worlds]
    line: Line = {
        "games": len(results),
        "wins": sum(won for _, won, _, _ in results),
        "score": round(statistics.fmean(score for score, _, _, _ in results), 4),
        "damage": round(statistics.fmean(damage for _, _, damage, _ in results), 3),
    }
    if isinstance(worlds[0], int):
        line["reached"] = [sum(r[3] > i for r in results) for i in range(len(MILESTONES))]
    return line


def film(job: tuple[Numbers, Path]) -> Line:
    numbers, path = job
    recorder = None
    for game in moves(numbers, FILM_SEED):
        recorder = recorder or Recorder(game)
        recorder.frame()
    write_film(recorder, path)
    return {
        "file": f"{path.parent.name}/{path.name}",
        "seed": FILM_SEED,
        "won": game.status == "won",
        "milestones": list(game.milestones),
        "steps": game.step_count,
    }


# --- The folder -------------------------------------------------------------------------------------------


def replace(path: Path, text: str) -> None:
    """The old file or the new one, never a half of it."""
    other = path.with_suffix(".new")
    other.write_text(text, encoding="utf-8")
    os.replace(other, path)


class Training:
    """The state after the last finished round, and the lines that were written up to then."""

    def __init__(self, folder: Path, settings: Any, course: str = "fight") -> None:
        self.folder, self.settings, self.course = folder, settings, course
        self.round, self.seconds = -1, 0.0
        self.numbers: Numbers = dict(DEFAULTS)
        self.spread: Numbers = {}
        self.rng = random.Random(settings.seed)
        self.lines: list[Line] = []
        self.more: Line = {}  # what else a course wants to remember
        (folder / "films").mkdir(parents=True, exist_ok=True)
        if (folder / "state.json").is_file():
            self.load()

    def load(self) -> None:
        state = json.loads((self.folder / "state.json").read_text(encoding="utf-8"))
        if (state["schema"], state.get("course")) != (SCHEMA, self.course):
            raise SystemExit(f"{self.folder} holds another kind of training. Add --new to start again.")
        self.settings = type(self.settings)(**state["settings"])
        self.more = state["more"]
        self.round, self.seconds = state["round"], state["seconds"]
        self.numbers, self.spread = state["numbers"], state["spread"]
        version, inner, gauss = state["rng"]
        self.rng.setstate((version, tuple(inner), gauss))
        text = (self.folder / "rounds.jsonl").read_text(encoding="utf-8")
        # A line is written before the state. If the two were cut apart, the round is played again.
        self.lines = [json.loads(line) for line in text.splitlines()[: state["lines"]]]
        self.write_lines()

    def write_lines(self) -> None:
        replace(self.folder / "rounds.jsonl", "".join(json.dumps(line) + "\n" for line in self.lines))

    def add(self, line: Line) -> None:
        self.lines.append(line)
        with (self.folder / "rounds.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(line) + "\n")

    def save(self) -> None:
        """All lines up to now count, and the next start goes on from here."""
        replace(self.folder / "numbers.json", json.dumps(self.numbers, indent=1) + "\n")
        state = {
            "schema": SCHEMA,
            "course": self.course,
            "more": self.more,
            "settings": asdict(self.settings),
            "round": self.round,
            "seconds": round(self.seconds, 1),
            "numbers": self.numbers,
            "spread": self.spread,
            "rng": self.rng.getstate(),
            "lines": len(self.lines),
        }
        replace(self.folder / "state.json", json.dumps(state) + "\n")


# --- The training -----------------------------------------------------------------------------------------


class Trainer:
    """The training of the fight. `train_whole.py` changes what a round is, and shares the rest."""

    learns = (
        "It learns how to move in the fight with the worm, starting from nothing. "
        "Its plan for the rest of the game is written by hand, and changes only after round 8."
    )
    course, shown = "fight", "centre"
    enough = 12  # rounds to suggest to somebody who has done fewer

    def __init__(self, training: Training, pool: Any, rounds: int) -> None:
        self.t, self.pool, self.s, self.rounds = training, pool, training.settings, rounds
        self.started = time.perf_counter() - training.seconds

    def all[J, R](self, work: Callable[[J], R], jobs: Iterable[J], chunk: int = 1) -> list[R]:
        # Waiting with a limit lets Ctrl+C through on every system.
        return self.pool.map_async(work, list(jobs), chunksize=chunk).get(timeout=24 * 3600)

    def look(self) -> Line:
        """The bot as it is now, on worlds that training never uses, and its film."""
        path = self.t.folder / "films" / f"{self.t.round:03}.json"
        shown = self.pool.apply_async(film, ((self.t.numbers, path),))
        seeds = CURVE_SEEDS[: self.s.checks]
        jobs = [(self.t.numbers, seed) for seed in seeds]
        games = self.all(checked, jobs)
        filmed = shown.get(timeout=24 * 3600)
        self.first_times([*zip(jobs, games, strict=True), ((self.t.numbers, FILM_SEED), filmed)])
        reached = [len(game["milestones"]) for game in games]
        return {
            "check": {
                "seeds": [seeds[0], seeds[-1]],
                "games": len(seeds),
                "wins": sum(game["won"] for game in games),
                "mean_milestones": round(statistics.fmean(reached), 3),
                "reached": [sum(n > i for n in reached) for i in range(len(MILESTONES))],
            },
            "film": filmed | {"milestones": len(filmed["milestones"]), "of": self.shown},
        }

    def first_times(self, lives: Sequence[tuple[tuple[Numbers, int], Line]]) -> None:
        """What `checked` was asked, and what it gave: `moments.py` looks there for milestones that are new.

        Not in this training. Its plan is written by hand, and reaches most of them before any training.
        """

    def openings(self) -> tuple[list[int], list[bytes]]:
        """Fights for this round only: worlds in which the bot, as it is now, wakes the worm."""
        seeds: list[int] = []
        saved: list[bytes] = []
        while len(saved) < self.s.fights:
            some = self.t.rng.sample(TRAINING_SEEDS, self.s.fights + 4)
            found = self.all(opening, [(self.t.numbers, seed) for seed in some])
            for seed, one in zip(some, found, strict=True):
                if one and seed not in seeds and len(saved) < self.s.fights:
                    seeds.append(seed)
                    saved.append(one)
        return seeds, saved

    def first_look(self) -> None:
        t = self.t
        t.round = 0
        t.lines = []
        t.write_lines()
        start: Line = {
            "kind": "start",
            "schema": SCHEMA,
            "settings": asdict(self.s),
            "learns": self.learns,
            "milestones": list(MILESTONES),
            "check_seeds": [CURVE_SEEDS[0], CURVE_SEEDS[self.s.checks - 1]],
            "test_seeds": [TEST_SEEDS[0], TEST_SEEDS[self.s.tests - 1]],
            "film_seed": FILM_SEED,
        }
        t.add(start | self.plan())
        line: Line = {"kind": "round", "round": 0, "stage": "untrained", "seeds": [], "kept": []}
        line |= {"best_member": None, "best": None, "mean": None}
        self.finish(line | self.untrained() | self.look())

    def plan(self) -> Line:
        """What can change between two starts of the same training."""
        return {"rounds": self.rounds, "cores": os.cpu_count()}

    def untrained(self) -> Line:
        """What a round line needs besides the check and the film."""
        return {"numbers": dict(self.t.numbers), "spread": {}}

    def one_round(self) -> None:
        t, s = self.t, self.s
        number = t.round + 1
        fights = number <= FIGHT_ROUNDS
        wide = dict.fromkeys(FIGHT, 1.0) if fights else WIDE
        search = Search({n: t.numbers[n] for n in wide}, wide, t.rng)
        if number not in (1, FIGHT_ROUNDS + 1):
            search.spread = dict(t.spread)
        stage = "fight" if fights else "whole game"
        worlds: Sequence[bytes | int]
        if fights:
            seeds, worlds = self.openings()
        else:
            seeds = worlds = t.rng.sample(TRAINING_SEEDS, s.games)
        tried = search.ask(s.crowd)
        scores: list[float] = []
        measured = self.pool.imap(member, [(one, worlds) for one in tried])
        for i in range(s.crowd):
            line = {"kind": "member", "round": number, "stage": stage, "member": i}
            t.add(line | measured.next(timeout=24 * 3600))
            scores.append(t.lines[-1]["score"])
        kept = sorted(range(s.crowd), key=lambda i: -scores[i])[: s.keep]  # as `tell` does
        search.tell(tried, scores, s.keep)
        t.round, t.numbers, t.spread = number, t.numbers | search.centre, search.spread
        line = {
            "kind": "round",
            "round": number,
            "stage": stage,
            "seeds": seeds,
            "kept": kept,
            "best_member": kept[0],
            "best": max(scores),
            "mean": round(statistics.fmean(scores), 4),
            "numbers": dict(t.numbers),
            "spread": {name: round(value, 4) for name, value in t.spread.items()},
        }
        self.finish(line | self.look())

    def spent(self) -> float:
        """Seconds of training so far, without the pauses."""
        return round(time.perf_counter() - self.started, 1)

    def finish(self, line: Line) -> None:
        self.t.seconds = time.perf_counter() - self.started
        self.t.add(line | {"seconds": round(self.t.seconds, 1)})
        self.t.save()
        print(told(self.t.lines[-1]), flush=True)

    def tested(self) -> bool:
        return any(line["kind"] == "test" and line["round"] == self.t.round for line in self.t.lines)

    def test(self) -> None:
        """The numbers of the last round, on worlds that nothing before has used."""
        seeds = TEST_SEEDS[: self.s.tests]
        print(f"Testing on {len(seeds)} worlds that it has never seen ...", flush=True)
        results = self.all(played, [(self.t.numbers, seed) for seed in seeds])
        wins = sum(won for won, _ in results)
        low, high = between(wins, len(seeds))
        line = {
            "kind": "test",
            "round": self.t.round,
            "seeds": [seeds[0], seeds[-1]],
            "games": len(seeds),
            "wins": wins,
            "low": low,
            "high": high,
            "mean_milestones": round(statistics.fmean(n for _, n in results), 3),
            "times_tested": 1 + sum(old["kind"] == "test" for old in self.t.lines),
            "reached": [sum(n > i for _, n in results) for i in range(len(MILESTONES))],
            "others": others(seeds),
            "further": command(self.t.folder, self.course, max(self.enough, self.t.round + 10)),
        }
        self.finish(line)


def between(wins: int, games: int) -> tuple[float, float]:
    """The share of wins that chance allows for: Wilson's interval, right 95 times in 100."""
    share, z = wins / games, 1.96
    middle = share + z * z / (2 * games)
    room = z * math.sqrt(share * (1 - share) / games + z * z / (4 * games * games))
    below = 1 + z * z / games
    return round((middle - room) / below, 2), round((middle + room) / below, 2)


def command(folder: Path, course: str, rounds: int) -> str:
    """What to type to train further in this folder."""
    words = ["uv run python -m core.cli train deeproot"]
    name = "deeproot-training"
    if course != "whole":
        words.append(f"--only {course}")
        name += f"-{course}"
    words.append(f"--rounds {rounds}")
    folder = folder.resolve()
    if folder != REPOSITORY / "runs" / name:
        inside = folder.is_relative_to(REPOSITORY)
        words.append(
            f"--out {shlex.quote((folder.relative_to(REPOSITORY) if inside else folder).as_posix())}"
        )
    return " ".join(words)


def others(seeds: Sequence[int]) -> dict[str, int]:
    """Wins of the bots in the README, if they were measured on just these worlds."""
    results = json.loads((HERE / "training" / "comparison.json").read_text(encoding="utf-8"))["test"]
    if results["seeds"] != [seeds[0], seeds[-1]]:
        return {}
    names = {"untrained": "from zero", "by_hand": "today's bot, fight by hand", "shipped": "trained"}
    return {key: results["bots"][name]["wins"] for key, name in names.items()}


def told(line: Line) -> str:
    minutes = f"{int(line['seconds']) // 60}:{int(line['seconds']) % 60:02}"
    if line["kind"] == "test":
        text = f"{minutes}  Test: won {line['wins']} of {line['games']} new worlds. "
        text += f"Over many more worlds it would win {line['low']:.0%} to {line['high']:.0%}."
        if known := line["others"]:
            text += "\n      On the same worlds, bots with a plan written by hand won "
            text += f"{known['untrained']} with an untrained fight, {known['by_hand']} with a fight written "
            text += f"by hand, and {known['shipped']} after training."
        if line["times_tested"] > 1:
            text += f"\n      This is test number {line['times_tested']} on these worlds. "
            text += "Picking the best of several tests flatters."
        return text
    check, film = line["check"], line["film"]
    text = f"{minutes}  Round {line['round']:<2} {line['stage']:<10} "
    text += f"on {check['games']} worlds it does not train on: {check['mean_milestones']:.1f} milestones, "
    text += f"{check['wins']:>2} won"
    if line["kept"]:
        text += f"   score best {line['best']:.2f}, mean {line['mean']:.2f}"
    return text + f"   world {film['seed']}: {'won' if film['won'] else 'lost'}, step {film['steps']}"


def end(pool: Any, patience: float = 5) -> None:
    """Ends the other processes. It takes a moment, and never longer than `patience`.

    `Pool.terminate` alone can wait forever: it ends processes that are sending a large result, and then
    waits for the rest of it, or for its turn to send. What still runs by then is killed.
    """
    ending = threading.Thread(target=pool.terminate, daemon=True)
    ending.start()
    ending.join(patience)
    for other in multiprocessing.active_children():
        other.kill()
        other.join()


@contextlib.contextmanager
def helpers() -> Iterator[Any]:
    pool = multiprocessing.Pool(initializer=ignore_ctrl_c)
    try:
        yield pool
    finally:
        end(pool)


def train(folder: Path, rounds: int, settings: Any, trainer_of: type[Trainer] = Trainer) -> bool:
    """True when it got to the end, False when somebody stopped it."""
    training = Training(folder, settings, trainer_of.course)
    if training.round >= 0:
        print(f"Going on after round {training.round}, from {folder}", flush=True)
        for line in training.lines:
            if line["kind"] in ("round", "test"):
                print(told(line), flush=True)
    with helpers() as pool:
        try:
            trainer = trainer_of(training, pool, rounds)
            if training.round < 0:
                trainer.first_look()
            elif training.round < rounds or not trainer.tested():
                training.lines[0] |= trainer.plan()
                training.write_lines()
            while training.round < rounds:
                trainer.one_round()
            if not trainer.tested():
                trainer.test()
        except KeyboardInterrupt:
            ignore_ctrl_c()  # a second one must not break off the clean end
            further = command(folder, trainer_of.course, rounds)
            training.add({"kind": "stop", "further": further})
            print(f"\nStopped. To go on after the last finished round:\n  {further}", flush=True)
            return False
    print(f"The numbers are in {folder / 'numbers.json'}")
    further = next(line["further"] for line in reversed(training.lines) if line["kind"] == "test")
    print(f"To train further:\n  {further}\nTo start again, add --new.")
    return True


def set_aside(folder: Path) -> None:
    """Nothing is deleted: the old training gets a number."""
    if folder.exists():
        number = next(n for n in range(1, 10_000) if not folder.with_name(f"{folder.name}-{n}").exists())
        print(f"The earlier training is now in {folder.rename(folder.with_name(f'{folder.name}-{number}'))}")


def start(about: str | None, trainer: type[Trainer], full: type[Any], quick: Any, rounds: int) -> None:
    """The command line, the same for every kind of training."""
    parser = argparse.ArgumentParser(description=about, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rounds", type=int, help=f"in all, default {rounds}. More of them train further")
    parser.add_argument("--quick", action="store_true", help="one tiny round, to see that it works")
    parser.add_argument("--new", action="store_true", help="start again, and keep the earlier training")
    parser.add_argument("--seed", type=int, default=0, help="another number gives another training")
    parser.add_argument("--out", type=Path, required=True, help="the folder to write to")
    args = parser.parse_args()
    # A shell script starts background programs with Ctrl+C switched off.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    if args.rounds is not None and args.rounds < 1:
        parser.error("--rounds must be at least 1")
    if args.new:
        set_aside(args.out)
    settings = type(quick)(**{**asdict(quick if args.quick else full()), "seed": args.seed})
    train(args.out, args.rounds or (1 if args.quick else rounds), settings, trainer)


def main() -> None:
    start(__doc__, Trainer, Settings, QUICK, FIGHT_ROUNDS)


if __name__ == "__main__":
    main()
