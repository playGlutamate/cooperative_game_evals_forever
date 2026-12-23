"""Watch it learn: up to three runs in the same world, side by side, and what training did to the bot.

    python3 learn_page.py page.html --zero zero.json --hand hand.json --trained trained.json \\
        --curve training/curve.json --comparison training/comparison.json --note "Who, when"

Whatever is missing stays an empty place that says so. The page never fills it with something else.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

WEB = Path(__file__).resolve().parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from film_page import assemble, pack, read_film  # noqa: E402

# The names in `reference_bot/evaluate.py`.
NAMES = {"zero": "from zero", "hand": "today's bot, fight by hand", "trained": "trained"}
# The recorded runs of `recorded_page`: one world, chosen before anybody had seen it played.
SEED = 4242
RECORDED = {"zero": "checkpoint000", "hand": "hand_fight", "trained": "checkpoint015"}
FIELDS = ("checkpoint", "stage", "games", "wins", "mean_milestones")


def check_films(films: dict[str, bytes]) -> int:
    """All runs must be real and start in the very same world. Returns its seed."""
    worlds = set()
    for name, film in films.items():
        data = read_film(film)
        if data.get("synthetic"):
            raise ValueError(f"the {name} film is synthetic: only real runs belong here")
        worlds.add((data["seed"], json.dumps([data["size"], data["palette"], data["blocks"]])))
    if len(worlds) != 1:
        raise ValueError("the films must start in the same world")
    return next(iter(worlds))[0]


def figures(curve: dict[str, Any] | None, comparison: dict[str, Any] | None) -> dict[str, Any]:
    """The numbers for the page, copied and never worked out here."""
    told: dict[str, Any] = {"curve": None, "test": None}
    groups = comparison or {}
    if curve:
        rows = [{key: row[key] for key in FIELDS} for row in curve["rows"]]
        if len({row["games"] for row in rows}) != 1:
            raise ValueError("every point of the curve must stand for the same number of games")
        told["curve"] = {"seeds": curve["curve_seeds"], "rows": rows, "hand": None}
        shipped = curve.get("shipped_checkpoint")
        if shipped is not None and shipped not in [row["checkpoint"] for row in rows]:
            raise ValueError("the shipped checkpoint is not on the curve")
        told["curve"]["shipped"] = shipped
        same = groups.get("curve")
        if same and same["seeds"] == curve["curve_seeds"]:
            by_hand = same["bots"][NAMES["hand"]]
            if by_hand["games"] != rows[0]["games"]:
                raise ValueError("the hand-written bot was measured on another number of games")
            told["curve"]["hand"] = by_hand["wins"]
    if test := groups.get("test"):
        told["test"] = {
            "seeds": test["seeds"],
            "bots": {key: {k: test["bots"][name][k] for k in ("games", "wins", "mean_milestones")}
                     for key, name in NAMES.items() if name in test["bots"]},
        }  # fmt: skip
    return told


def build_learn_page(
    films: dict[str, bytes],
    curve: dict[str, Any] | None = None,
    comparison: dict[str, Any] | None = None,
    note: str = "",
) -> str:
    unknown = set(films) - set(NAMES)
    if unknown or not films:
        raise ValueError(f"films must be some of {', '.join(NAMES)}")
    seed = check_films(films)
    tags = [
        f'<script type="text/plain" id="film-{name}">{pack(film)}</script>' for name, film in films.items()
    ]
    facts = json.dumps({"seed": seed, "note": note, **figures(curve, comparison)}).replace("<", "\\u003c")
    tags.append(f'<script type="application/json" id="facts-data">{facts}</script>')
    return assemble("\n".join(tags), page_name="learn.html")


def play_again(run: str, folder: Path) -> bytes:
    """The film of a recorded run, made by playing its actions in the game once more."""
    game, film = WEB.parent, folder / f"{run}.json"
    actions = game / "films" / f"seed{SEED}_{run}.actions.json"
    command = [sys.executable, str(game / "play.py"), "replay", str(actions)]
    command += ["--seed", str(SEED), "--film", str(film)]
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
    return film.read_bytes()


def recorded_page() -> str:
    """The page of the three recorded runs, with the numbers of the training that made the bot."""
    training = WEB.parent.parent / "reference_bot" / "training"
    curve, comparison = (
        json.loads((training / name).read_text(encoding="utf-8"))
        for name in ("curve.json", "comparison.json")
    )
    if RECORDED["trained"] != f"checkpoint{curve['shipped_checkpoint']:03}":
        raise ValueError("the recorded run of the trained bot is not by the checkpoint that ships")
    with tempfile.TemporaryDirectory() as folder:
        films = {name: play_again(run, Path(folder)) for name, run in RECORDED.items()}
    return build_learn_page(films, curve, comparison)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("page", type=Path, help="the HTML file to write")
    for name in NAMES:
        parser.add_argument(f"--{name}", type=Path, help=f"the film of the bot {name!r}")
    parser.add_argument("--curve", type=Path, help="curve.json, written by train.py")
    parser.add_argument("--comparison", type=Path, help="comparison.json, written by evaluate.py")
    parser.add_argument("--note", default="", help="one line under the title")
    args = parser.parse_args()
    films = {name: getattr(args, name).read_bytes() for name in NAMES if getattr(args, name)}
    numbers = [
        json.loads(p.read_text(encoding="utf-8")) if p else None for p in (args.curve, args.comparison)
    ]
    args.page.write_text(build_learn_page(films, *numbers, args.note), encoding="utf-8")
    missing = [name for name in NAMES if name not in films]
    print(f"wrote {args.page} ({args.page.stat().st_size / 1e6:.1f} MB)")
    if missing:
        print(f"empty places: {', '.join(missing)}")


if __name__ == "__main__":
    main()
