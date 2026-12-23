"""Programs that play the task through its own tools: the reference, and simpler ones to compare it with.

    uv run python <path to this file>             # what each one reaches, and in how many calls
    uv run python <path to this file> --write     # write the reference's calls to task/solution/actions.json
    uv run python <path to this file> --stances   # which answers to the worm win its fight

They see what `look` shows, and decide by fixed rules.
"""

from __future__ import annotations

import json
import pickle
import sys
from collections.abc import Callable
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(REPOSITORY), str(HERE.parents[1] / "environment"), str(HERE / "task/shared")]
sys.path.insert(0, str(HERE / "task/session"))

from deeproot.engine import Game  # noqa: E402
from roots_rules import GOALS  # noqa: E402
from roots_session import STANCES, RootsSession  # noqa: E402
from walker import place  # noqa: E402

from interfaces import ToolCall  # noqa: E402

MOST_CALLS = 400
SPOTS = [(x, z) for x in (8, 20, 32, 44, 56) for z in (8, 20, 32, 44, 56)]
KIT = (("iron_sword", 4), ("iron_plate", 7), ("iron_helm", 5), ("iron_boots", 4), ("iron_pick", 4))


class Over(Exception):
    """The game has ended, or the calls have run out."""


class Hand:
    """Makes calls, and keeps them."""

    def __init__(self) -> None:
        self.session, self.calls = RootsSession(), []
        self.been: set[tuple[int, int, int]] = set()

    def use(self, tool: str, **arguments: object) -> str:
        if self.session.over or len(self.calls) >= MOST_CALLS:
            raise Over
        self.calls.append({"player": 0, "tool": tool, "arguments": arguments})
        answer = self.session.call(ToolCall(tool, arguments))
        if answer.is_error:
            raise RuntimeError(answer.content[0].text)
        return str(answer.content[0].text)

    @property
    def seen(self) -> dict:
        return self.session.walker.o

    def have(self, item: str) -> int:
        return self.session.walker.count(item)

    def knows(self, letters: str) -> bool:
        return bool(self.session.walker.find(letters))

    def reached(self) -> list[str]:
        return [goal for goal in GOALS if goal in self.session.game.milestones]

    def care(self) -> None:
        """Eat when hungry, rest when hurt, and look for food when there is none."""
        meals = [m for m in ("cooked_meat", "glowcap", "berry", "meat") if self.have(m)]
        if self.seen["food"] <= 12 and meals:
            self.use("eat", item=meals[0], times=2)
        elif self.seen["food"] <= 6 and self.knows("o"):
            self.use("collect", what="glowcap", count=5)
        elif self.seen["food"] <= 6 and self.knows("b"):
            self.use("collect", what="berry", count=6)
        if self.seen["health"] <= 10 and self.seen["food"] >= 12:
            self.use("rest", steps=120)

    def seek(self, what: str, count: int, level: int) -> None:
        """Collect, and go to the nearest place not yet visited at that height when nothing more is known."""
        letters = {"iron_ore": "i", "coal": "c", "gall": "G", "log": "LP"}[what]
        start = self.amount(what)
        while (missing := count - (self.amount(what) - start)) > 0:
            self.care()
            if self.knows(letters):
                self.use("collect", what=what, count=missing)
                continue
            here = self.seen["pos"]
            new = [(x, z) for x, z in SPOTS if (x, level, z) not in self.been]
            x, z = min(new, key=lambda spot, here=here: abs(spot[0] - here[0]) + abs(spot[1] - here[2]))
            self.been.add((x, level, z))
            self.use("go_to", x=x, y=level, z=z)

    def amount(self, what: str) -> int:
        return 4 - self.seen["galls_left"] if what == "gall" else self.have(what)


def forge(hand: Hand, wanted: tuple[tuple[str, int], ...]) -> None:
    """Ore and coal into ingots, and ingots into tools, at stations that are carried along."""
    ingots = sum(n for _, n in wanted)
    if hand.have("stone") < 14:
        hand.use("collect", what="stone", count=14)
    if hand.have("log") + hand.have("plank") // 4 < 5:
        hand.use("collect", what="log", count=5)
    while hand.have("plank") < 12 and hand.have("log"):
        hand.use("craft", item="plank", times=min(3, hand.have("log")))
    if not hand.have("workbench"):
        hand.use("craft", item="workbench", times=1)
    hand.use("set_up", what="workbench")
    if not hand.have("furnace"):
        hand.use("craft", item="furnace", times=1)
    hand.use("set_up", what="furnace")
    if hand.have("meat"):
        hand.use("craft", item="cooked_meat", times=hand.have("meat"))
    hand.use("craft", item="ingot", times=ingots)
    for item, _ in wanted:
        hand.use("craft", item=item, times=1)
    hand.use("pack_up")


def descend(hand: Hand) -> None:
    x, _, z = hand.seen["pos"]
    while hand.seen["pos"][1] > 8:
        hand.care()
        hand.use("go_to", x=x, y=5, z=z)


def battle(hand: Hand, stances: dict[str, str]) -> None:
    while not hand.have("heartseed"):
        worm = next((m for m in hand.seen["mobs"] if m["kind"] == "gnaw"), None)
        if worm:
            hand.use("fight", stance=stances[worm["act"]])
        elif hand.seen["health"] < 14 or hand.seen["food"] < 12:
            hand.care()
            hand.use("rest", steps=10)
        else:
            hand.use("rest", steps=10)


# The best of nine ways, each tried in twelve fights that began a few steps apart: it won ten of them.
CAREFUL = {"circle": "close_in", "charge": "sidestep", "stunned": "close_in"}


def reference(hand: Hand, stances: dict[str, str] = CAREFUL) -> None:
    for _ in range(2):
        if any(m["kind"] == "puffling" for m in hand.seen["mobs"]):
            hand.use("hunt")
    hand.seek("log", 6, 28)
    hand.seek("iron_ore", 24, 20)
    hand.seek("coal", 24, 20)
    forge(hand, KIT)
    descend(hand)
    hand.seek("gall", 3, 5)
    while hand.seen["health"] < 19 and hand.seen["food"] >= 12:
        hand.use("rest", steps=100)
    hand.seek("gall", 1, 5)
    battle(hand, stances)
    x, y, z = hand.seen["sapling"]
    while not near(hand):
        hand.care()
        hand.use("go_to", x=x + 1, y=y, z=z)
    hand.use("plant")


def near(hand: Hand) -> bool:
    return sum(abs(a - b) for a, b in zip(hand.seen["pos"], hand.seen["sapling"], strict=True)) <= 4


def nothing(hand: Hand) -> None:
    while True:
        hand.use("rest", steps=400)


def one_ingot(hand: Hand) -> None:
    """Takes what lies nearby, and stops when nothing more is known."""
    hand.use("collect", what="iron_ore", count=24)
    hand.use("collect", what="coal", count=24)
    hand.use("collect", what="log", count=6)
    forge(hand, (("iron_sword", 4),))


def bare(hand: Hand) -> None:
    """Goes straight down as soon as it has an iron pick, without armour."""
    hand.seek("iron_ore", 4, 20)
    hand.seek("coal", 4, 20)
    forge(hand, (("iron_pick", 4),))
    descend(hand)
    hand.seek("gall", 4, 5)


def always(stance: str) -> Callable[[Hand], None]:
    """The reference with one answer to everything that the worm does."""
    return lambda hand: reference(hand, dict.fromkeys(CAREFUL, stance))


def careless(hand: Hand) -> None:
    """The reference, but it never eats and never rests to heal."""
    hand.care = lambda: None  # type: ignore[method-assign]
    reference(hand)


PLAYERS: dict[str, Callable[[Hand], None]] = {
    "does nothing": nothing,
    "takes what is near": one_ingot,
    "goes down without armour": bare,
    "never eats": careless,
    "always keeps away from the worm": always("keep_away"),
    "always closes in on the worm": always("close_in"),
    "reference": reference,
}


def play(player: Callable[[Hand], None]) -> Hand:
    hand = Hand()
    try:
        player(hand)
    except Over:
        pass
    return hand


def ready_to_fight(wait: int) -> bytes:
    """The reference's game when the last gall is cut, and some steps later."""

    class Ready(Exception):
        pass

    hand, use = Hand(), Hand.use

    def watched(tool: str, **arguments: object) -> str:
        if not hand.seen["galls_left"]:
            raise Ready
        return use(hand, tool, **arguments)

    hand.use = watched  # type: ignore[method-assign]
    try:
        reference(hand)
    except Ready:
        for _ in range(wait):
            use(hand, "rest", steps=1)
    return pickle.dumps((hand.session.game.to_json(), hand.session.walker))


def one_fight(job: tuple[tuple[str, str], bytes]) -> tuple[tuple[str, str], int]:
    """Returns the health that is left. 0 is a defeat."""
    (circle, charge), saved = job
    state, walker = pickle.loads(saved)
    hand = Hand()
    hand.session.game, hand.session.walker = Game.from_json(state), walker
    try:
        battle(hand, {"circle": circle, "charge": charge, "stunned": "close_in"})
    except Over:
        return (circle, charge), 0
    return (circle, charge), hand.session.game.players[0].health


def compare_stances() -> None:
    ways = [(circle, charge) for circle in STANCES for charge in STANCES]
    with Pool() as pool:
        saved = pool.map(ready_to_fight, range(0, 24, 2))
        results = pool.map(one_fight, [(way, game) for way in ways for game in saved])
    for way in ways:
        left = [health for tried, health in results if tried == way]
        print(f"circling {way[0]}, charging {way[1]}, stunned close_in: "
              f"won {sum(h > 0 for h in left)} of {len(left)}")  # fmt: skip


def main() -> None:
    if "--stances" in sys.argv:
        compare_stances()
        return
    for name, player in PLAYERS.items():
        hand = play(player)
        p, game = hand.session.game.players[0], hand.session.game
        print(f"{name}: {len(hand.reached())} of {len(GOALS)} goals ({', '.join(hand.reached())}), "
              f"{len(hand.calls)} calls, {game.status} at {game.step_count}, health {p.health}")  # fmt: skip
        if name == "reference" and "--write" in sys.argv:
            lines = ",\n".join("  " + json.dumps(call) for call in hand.calls)
            (HERE / "task/solution/actions.json").write_text(f"[\n{lines}\n]\n", encoding="utf-8")
        if "-v" in sys.argv:
            for call in hand.calls:
                print("   ", call["tool"], call["arguments"])


__all__ = ["PLAYERS", "place", "play"]
if __name__ == "__main__":
    main()
