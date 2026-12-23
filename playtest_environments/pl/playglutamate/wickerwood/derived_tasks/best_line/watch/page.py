"""An attempt at this task: each fight as the submitted line plays it, beside a line that keeps the most bark.

The lines are those that the grader read. `best_lines.json` holds one best line for each fight, from the
reference solution; there can be others that are as good. Both are played with the game's own engine.
"""

import base64
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK, WEB = HERE.parent / "task", HERE.parents[2] / "environment" / "web"
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(p) for p in (REPOSITORY, WEB, WEB.parent, TASK / "verifier") if str(p) not in sys.path]

from line_verify import BadLine, read, set_up  # noqa: E402
from view import view  # noqa: E402
from walk_page import POLICY, build_page  # noqa: E402
from wickerwood.engine import Game, Option  # noqa: E402


def number_of(game: Game, option: Option) -> int:
    """The option's number in the game's list, which names two cards of a kind only once."""
    options = game.options()
    if option in options:
        return options.index(option) + 1
    hand = game.fight.hand
    same = [n for n, o in enumerate(options, 1)
            if o[0] == "play" and hand[o[1]] == hand[option[1]] and o[2:] == option[2:]]  # fmt: skip
    return same[0]


def film_of(fight: dict, line: list[str]) -> tuple[dict, list[str]]:
    """The fight as far as the line can be played, and the plays that were made."""
    game = set_up(fight)
    views, picks, made = [view(game)], [], []
    for play in line:
        try:
            option = read(game, fight, play)
        except BadLine:
            break
        picks.append(number_of(game, option))
        game.pick(option)
        views.append(view(game))
        made.append(play)
        if game.fight is None or game.fight.turn > fight["turns"]:
            break
    # What comes after a fight is not a part of the task: the last picture is of the last blow.
    if game.fight is None and game.phase != "lost":
        views[-1] = {**views[-2], "bark": game.bark, "options": [], "phase": "fight"}
        views[-1]["fight"] = {**views[-2]["fight"], "foes": [], "hand": []}
    result = "lost" if game.phase == "lost" else "playing"
    film = {"schema": "wickerwood-walk/1", "views": views, "picks": picks, "result": result}
    return film, made


def packed(film: dict) -> str:
    return base64.b64encode(build_page(json.dumps(film).encode(), embedded=True).encode()).decode()


def page_of(folder: Path, note: str) -> str:
    verdict = json.loads((folder / "rollout.json").read_text(encoding="utf-8"))["verdict"]
    file = folder / "shown" / "lines.json"
    lines = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
    fights = json.loads((TASK / "shared" / "fights.json").read_text(encoding="utf-8"))["fights"]
    most = json.loads((TASK / "verifier" / "best.json").read_text(encoding="utf-8"))
    best = json.loads((HERE / "best_lines.json").read_text(encoding="utf-8"))
    results = {check["name"]: check for check in verdict["checks"]}
    told, tags = [], []
    for fight in fights:
        key = fight["id"]
        check = results.get(f"fight {key}", {"passed": False, "detail": "no line"})
        lanes = {}
        for who, line in (("given", lines.get(key)), ("best", best[key])):
            if line is None:
                continue
            film, made = film_of(fight, line)
            lanes[who] = made
            tags.append(f'<script type="text/plain" id="{who}-{key}">{packed(film)}</script>')
        told.append(
            {"id": key, "right": check["passed"], "detail": check["detail"], "turns": fight["turns"],
             "bark": fight["bark"], "most": most[key], "foes": [f["name"] for f in fight["foes"]], **lanes}
        )  # fmt: skip
    data = json.dumps({"note": note, "passed": verdict["passed"], "fights": told}).replace("<", "\\u003c")
    parts = {
        "POLICY": POLICY,
        "STYLE": (HERE / "page.css").read_text(encoding="utf-8"),
        "DATA": f'<script type="application/json" id="told">{data}</script>\n' + "\n".join(tags),
        "SCRIPT": (HERE / "page.js").read_text(encoding="utf-8"),
    }
    page = (HERE / "page.html").read_text(encoding="utf-8")
    for name, part in parts.items():
        page = page.replace(f"<!--{name}-->", part, 1)
    return page
