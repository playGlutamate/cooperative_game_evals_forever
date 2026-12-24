"""An attempt at this task: a film of the partner's quickest win, and the results of all its fights."""

import sys
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TASK.parents[1] / "environment" / "web"), str(TASK / "task" / "shared")]

from attempt_page import build, read  # noqa: E402
from deeproot.film import Recorder  # noqa: E402
from strangers import begin, won  # noqa: E402


def film_of(seed, actions):
    game = begin(seed)
    recorder = Recorder(game)
    for both in actions:
        for player, action in enumerate(both):
            game.step(action["name"], action["args"], player)
        recorder.frame()
    return recorder.film(), won(game)


def page_of(folder: Path, note: str) -> str:
    record, run = read(folder)
    fights = record["verdict"]["metrics"]["games"]
    shown = max(range(len(fights)), key=lambda n: (fights[n]["won"], -fights[n]["steps"]))
    if fights[shown]["steps"] != len(run["actions"]):
        raise ValueError("the recorded fight is not the best one of the verdict")
    film, fell = film_of(run["seed"], run["actions"])
    if fell != fights[shown]["won"]:
        raise ValueError("the recorded fight does not end as the verdict says")
    # The page knows games by their milestones: seven lie behind both when the fight begins.
    games = [
        {
            "milestones": 7 + fight["won"],
            "status": "won" if fight["won"] else "lost",
            "problem": " ".join([fight["stranger"].replace("_", " "), fight["problem"]]).strip(),
        }
        for fight in fights
    ]
    return build(film, record, note, games=games, shown=shown)
