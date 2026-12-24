"""The page of an attempt at a task in which somebody walks. `watch/page.py` of each task calls it.

It shows only what is in the folder of the rollout, and beside it a player of ours in the same woods, walked
anew. A submitted bot is never started here: that is for the grader's container. The record keeps the picks of
its best walk only, so that one can be watched, and of the others the page tells how far they came.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import re
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

WEB = Path(__file__).resolve().parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from walk_page import POLICY, build_page  # noqa: E402
from wickerwood import cards  # noqa: E402
from wickerwood.cards import FOES  # noqa: E402
from wickerwood.engine import FLOORS, Game  # noqa: E402
from wickerwood.walk import pack, played  # noqa: E402

type Json = dict[str, Any]
type Chooser = Callable[[Game], object]

STOP = object()  # what a chooser gives when its walk ends here


@dataclass(slots=True)
class Way:
    """One walk, up to `top`: its picks, its place on every floor that it entered, and who ended it."""

    seed: int
    top: int = FLOORS
    picks: list[int] = field(default_factory=list)
    lanes: str = ""
    by: str = ""
    floors: int = 0

    def told(self) -> Json:
        return {"lanes": self.lanes, "by": self.by, "there": self.floors >= self.top}


def load(path: Path, **modules: ModuleType) -> ModuleType:
    """A file as a module of its own. `modules` are what lies beside it in the container of its task."""
    spec = importlib.util.spec_from_file_location(f"wickerwood_{path.parent.name}_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    before = {name: sys.modules.get(name) for name in modules}
    sys.modules |= modules
    try:
        spec.loader.exec_module(module)
    finally:
        for name, old in before.items():
            if old is None:
                del sys.modules[name]
            else:
                sys.modules[name] = old
    return module


def walk(seed: int, choose: Chooser, top: int = FLOORS) -> Way:
    """`choose` gives the number of an option. As in the graders, nonsense becomes the last one."""
    way, game, foes = Way(seed, top), Game(seed), [""]
    while game.floors_cleared < top and (options := game.options()):
        if (number := choose(game)) is STOP:
            break
        if type(number) is not int or not 1 <= number <= len(options):
            number = len(options)
        option = options[number - 1]
        if option[0] == "go":
            way.lanes += str(option[1] if len(game.map[game.floor]) > 1 else 1)
        game.pick(option)
        way.picks.append(number)
        if game.fight is not None:
            foes = [foe.kind for foe in game.fight.foes]
        elif game.phase == "lost":
            way.by = foes[0]
    way.floors = game.floors_cleared
    return way


def again(seed: int, picks: Iterable[int], top: int = FLOORS) -> Way:
    """The walk of these picks, also if it was cut short."""
    left = iter(picks)
    return walk(seed, lambda _: next(left, STOP), top)


def recorded(folder: Path) -> tuple[Json, Json | None]:
    record = json.loads((folder / "rollout.json").read_text(encoding="utf-8"))
    file = folder / "replay.json"  # there is none if nothing could be graded
    return record, json.loads(file.read_text(encoding="utf-8")) if file.is_file() else None


def way_of(replay: Json, top: int = FLOORS) -> Way:
    picks = [step["action"]["args"]["number"] for step in replay["steps"]]
    return again(int(replay["initial_state"]["seed"]), picks, top)


def graded(record: Json, replay: Json | None, seeds: Sequence[int], top: int) -> list[Json]:
    """Every walk of the submitted bot, as the verdict tells it, and the best one as the replay has it."""
    walks: list[Json] = []
    for one in record["verdict"].get("metrics", {}).get("walks", []):
        there = one["floors"] >= top
        # On which way it went is not in the record, so its thread goes straight up.
        entered = one["floors"] + (0 if there or not one["picks"] else 1)
        cut = "" if there or one["status"] == "lost" else one["problem"] or "it stopped"
        walks.append({"lanes": "1" * entered, "by": "", "there": there, "cut": cut})
    if walks and replay is not None:
        way = way_of(replay, top)
        place = seeds.index(way.seed)
        told = record["verdict"]["metrics"]["walks"][place]
        if (told["floors"], told["picks"]) != (way.floors, len(way.picks)):
            raise ValueError("the recorded walk does not end as the verdict says")
        walks[place] |= way.told() | {"best": True, "way": way}
    return walks


def bots(
    folder: Path, note: str, *, seeds: Sequence[int], top: int, mark: int, given: Chooser, words: Json
) -> str:
    """For a task whose agent hands in a bot. `given` is the bot that it began with."""
    record, replay = recorded(folder)
    walks = graded(record, replay, seeds, top)
    there = sum(one["there"] for one in walks)
    before = [walk(seed, given, top) for seed in seeds]
    result = f"{words['did']} in {there} of {len(seeds)} hidden woods. {mark} were needed."
    start = {"title": "The bot it was given", "note": words["given"]}
    handed = {
        "title": "The bot it handed in",
        "who": note,
        "note": "Each light is where one walk ended.",
        "empty": "No walk was graded.",
    }
    return page(
        record,
        note,
        result=result if walks else "No bot could be graded.",
        kept=(
            "Of the bot that was handed in, the record keeps the picks of its best walk, so that one can be "
            "watched. Of the others it says how far they came, and their threads go straight up."
            if walks
            else record["verdict"]["summary"]
        ),
        top=top,
        mark=mark,
        there=words["there"],
        sides=[start | {"walks": [way.told() | {"way": way} for way in before]}, handed | {"walks": walks}],
    )


def page(record: Json, note: str, *, sides: list[Json], **told: Any) -> str:
    """Everything in one file. Each walk with a `way` gets a film, which the page plays when it is picked."""
    films: list[str] = []
    for side in sides:
        for one in side["walks"]:
            way = one.pop("way", None)
            if way is None or not way.picks:
                continue
            one["film"] = f"walk-{len(films)}"
            packed = base64.b64encode(pack(played(way.seed, way.picks))).decode()
            films.append(f'<script type="text/plain" id="{one["film"]}">{packed}</script>')
    # The game's own page once, with places for the film and for who played.
    empty = pack(played(0, []))
    shell = build_page(empty, "WHO-WALKED").replace(base64.b64encode(empty).decode(), "WALK-GOES-HERE", 1)
    if "WALK-GOES-HERE" not in shell or shell.count("WHO-WALKED") != 1:
        raise ValueError("the page of a walk has no place for its film and who played")
    data = {
        "who": note,
        "passed": record["verdict"]["passed"],
        "foes": {kind: foe.name for kind, foe in FOES.items()},
        "unit": "wood",
        "counted": "woods",
        "sides": sides,
        **told,
    }
    facts = json.dumps(data).replace("<", "\\u003c")
    parts = [
        f'<script type="application/json" id="told">{facts}</script>',
        f'<script type="text/plain" id="walk-page">{base64.b64encode(shell.encode()).decode()}</script>',
        *films,
    ]

    def read(name: str) -> str:
        return (WEB / name).read_text(encoding="utf-8")

    text = read("attempts.html").replace("<head>", f"<head>\n{POLICY}", 1)
    text = re.sub(
        r'<link rel="stylesheet" href="([\w.]+)">', lambda m: f"<style>\n{read(m[1])}</style>", text
    )
    text = text.replace("<script src=", "\n".join(parts) + "\n<script src=", 1)
    return re.sub(r'<script src="([\w.]+)"></script>', lambda m: f"<script>\n{read(m[1])}</script>", text)


def seen_by(observe: Callable[[Game], Json], bot: Any) -> Chooser:
    """A bot as its grader asks it: with what `observe` tells, after a round trip through JSON."""
    return lambda game: bot.act(json.loads(json.dumps(observe(game))))


CARDS = cards  # what lies as `cards.py` beside the bot of `halfway_bot`
