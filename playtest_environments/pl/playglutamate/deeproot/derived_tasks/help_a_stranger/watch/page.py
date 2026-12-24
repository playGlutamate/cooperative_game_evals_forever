"""An attempt at this task: a film of the partner's quickest win, who does what in it, and all results."""

import sys
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
sys.path[:0] = [
    str(TASK.parents[1] / "environment" / "web"),
    str(TASK / "task" / "shared"),
    str(TASK / "task" / "verifier"),
]

from attempt_page import build, read  # noqa: E402
from deeproot.film import Recorder  # noqa: E402
from hidden import HIDDEN  # noqa: E402
from strangers import Stranger, begin, won  # noqa: E402
from two_parts import two_parts  # noqa: E402

# Which of the strangers' words mean which deed.
CLAIMS = {words: part for part, words in Stranger.says.items() if words}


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
    about = {name: " ".join((HIDDEN[name].__doc__ or "").split()) for name in HIDDEN}
    beside = [
        {
            "name": name.replace("_", " "),
            "habit": habit,
            "fights": [
                {"won": f["won"], "steps": f["steps"], "problem": f["problem"], "shown": number == shown}
                for number, f in enumerate(fights)
                if f["stranger"] == name
            ],
        }
        for name, habit in about.items()
    ]
    name = fights[shown]["stranger"]
    return build(
        film,
        record,
        note,
        beside=[row for row in beside if row["fights"]],
        habit=[name.replace("_", " "), about[name]],
        # The seed decides which of the two is the stranger, as the grader does it.
        parts=two_parts(film, run["seed"] % 2, ("the stranger", "the partner"), CLAIMS),
    )
