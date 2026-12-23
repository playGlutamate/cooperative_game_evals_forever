"""Watch it learn: one bot before and after training in the same wood, and what training did over many woods.

`core.cli replay wickerwood --learn` calls `recorded_page()`. For other films:

    python3 learn_page.py page.html untrained.json.gz trained.json.gz --seed 7
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path
from typing import Any

WEB = Path(__file__).resolve().parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from walk_page import POLICY, book, build_page, read_walk  # noqa: E402

FILMS = WEB.parent / "films"
TRAINING = WEB.parents[1] / "derived_tasks" / "build_the_walker" / "training"
SEEDS = (4242, 4243)  # both fixed before anybody had seen them played
CURVE_SEEDS = (900_000, 900_399)  # as in `train.py`
WHO = ("untrained", "trained")

type Json = dict[str, Any]


def floors_of(walk: Json) -> list[int]:
    """For each floor from 0, the first view on it. The page keeps both runs on the same floor with this."""
    seen: dict[int, int] = {}
    for number, view in enumerate(walk["views"]):
        seen.setdefault(view["floor"], number)
    return [seen[floor] for floor in range(len(seen))]


def changes_of(walk: Json) -> list[Json]:
    """For each floor from 0, and for the end: the bark, and how the bundle has changed since the start."""
    views, names = walk["views"], {key: card["name"] for key, card in book()["cards"].items()}
    first = dict(views[0]["bundle"])
    bundle, bundles = first, []
    for view in views:
        # During a fight the view tells the hand and the piles, but not the bundle, which stays the same.
        bundle = dict(view["bundle"]) or bundle
        bundles.append(bundle)
    told = []
    for number in [*floors_of(walk), len(views) - 1]:
        now = bundles[number]
        more = {names[key]: now.get(key, 0) - first.get(key, 0) for key in sorted({*now, *first})}
        told.append({"bark": views[number]["bark"], "cards": sum(now.values()),
                     "changed": {name: count for name, count in more.items() if count}})  # fmt: skip
    return told


def story_of(walk: Json) -> Json:
    """What the page says about a run, all of it read from the film."""
    fights = [view for view in walk["views"] if view["fight"]]
    return {
        "floors": floors_of(walk),
        "states": changes_of(walk),
        "picks": len(walk["picks"]),
        "result": walk["result"],
        "last_foes": [
            {key: foe[key] for key in ("name", "bark", "max_bark")} for foe in fights[-1]["fight"]["foes"]
        ],
    }


def alike(first: Json, second: Json) -> int:
    """How many picks both runs begin with that are the same, in the same positions."""
    count = 0
    for a, b, one, two in zip(first["views"], second["views"], first["picks"], second["picks"], strict=False):
        if a != b or one != two:
            break
        count += 1
    return count


def wood_of(films: dict[str, bytes], seed: int) -> Json:
    walks = {who: read_walk(films[who]) for who in WHO}
    if walks["untrained"]["views"][0] != walks["trained"]["views"][0]:
        raise ValueError("both runs must begin in the same wood")
    return {
        "seed": seed,
        "runs": {who: story_of(walk) for who, walk in walks.items()},
        "alike": alike(*walks.values()),
        "last_floor": walks["trained"]["views"][0]["floors"],
    }


def build_learn_page(woods: dict[int, dict[str, bytes]], curve: list[Json], comparison: Json) -> str:
    """`woods` has both films for each seed. The page opens with the first."""
    told = {
        "woods": [wood_of(films, seed) for seed, films in woods.items()],
        "curve": [{"round": row["round"], "wins": row["won_of_400"]} for row in curve],
        "curve_seeds": CURVE_SEEDS,
        "comparison": comparison,
    }
    parts = [
        '<script type="application/json" id="told">' + json.dumps(told).replace("<", "\\u003c") + "</script>"
    ]
    for seed, films in woods.items():
        for who in WHO:
            inside = base64.b64encode(build_page(films[who], embedded=True).encode()).decode()
            parts.append(f'<script type="text/plain" id="page-{seed}-{who}">{inside}</script>')

    def read(name: str) -> str:
        return (WEB / name).read_text(encoding="utf-8")

    page = read("learn.html").replace("<head>", f"<head>\n{POLICY}", 1)
    page = re.sub(
        r'<link rel="stylesheet" href="([\w.]+)">', lambda m: f"<style>\n{read(m[1])}</style>", page
    )
    page = page.replace("<script src=", "\n".join(parts) + "\n<script src=", 1)
    return re.sub(r'<script src="([\w.]+)"></script>', lambda m: f"<script>\n{read(m[1])}</script>", page)


def numbers() -> tuple[list[Json], Json]:
    rows = (TRAINING / "curve.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(row) for row in rows], json.loads((TRAINING / "comparison.json").read_text("utf-8"))


def recorded_page() -> str:
    woods = {seed: {who: (FILMS / f"seed{seed}_{who}.json.gz").read_bytes() for who in WHO} for seed in SEEDS}
    return build_learn_page(woods, *numbers())


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("page", type=Path, help="the HTML file to write")
    for who in WHO:
        parser.add_argument(who, type=Path, help=f"the wickerwood-walk/1 film of the {who} bot")
    parser.add_argument("--seed", type=int, required=True, help="the seed of the wood, which no film tells")
    args = parser.parse_args()
    films = {who: getattr(args, who).read_bytes() for who in WHO}
    args.page.write_text(build_learn_page({args.seed: films}, *numbers()), encoding="utf-8")
    print(f"wrote {args.page}")


if __name__ == "__main__":
    main()
