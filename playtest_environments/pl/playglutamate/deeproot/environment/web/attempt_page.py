"""An attempt at a Deeproot task as a film, with what the agent did beside the picture.

The `watch/page.py` of each task calls `page_of_calls` or `page_of_bots` with the folder of a rollout.
Everything on the page comes from that folder: the film from the actions in `replay.json`, played again, the
calls from `transcript.jsonl`, and the result from `rollout.json`.
"""

from __future__ import annotations

import html
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

WEB = Path(__file__).resolve().parent
REPOSITORY = next(p for p in WEB.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(p) for p in (WEB, WEB.parent, REPOSITORY) if str(p) not in sys.path]

from deeproot.engine import Game  # noqa: E402
from deeproot.film import Recorder  # noqa: E402
from film_page import assemble, pack  # noqa: E402
from two_parts import two_parts, wake_of  # noqa: E402

from interfaces import ToolCall  # noqa: E402

LONGEST = 4000  # characters of one answer or one thought. The page says when it leaves some out.

type Json = dict[str, Any]


def read(folder: Path) -> tuple[Json, Json]:
    record, replay = (
        json.loads((folder / name).read_text(encoding="utf-8")) for name in ("rollout.json", "replay.json")
    )
    return record, replay["meta"]["run"]


def film_of(seed: int, actions: list[Any], given: int = 0) -> Json:
    """Plays the run again. The film leaves out the first steps, `given` to every attempt."""
    game = Game(seed, len(actions[0]) if actions and isinstance(actions[0], list) else 1)
    recorder = Recorder(game)
    for number, action in enumerate(actions, 1):
        for player, one in enumerate(action if isinstance(action, list) else [action]):
            game.step(one["name"], one.get("args"), player)
        if number == given:
            recorder = Recorder(game)
        elif number > given:
            recorder.frame()
    return recorder.film()


def short(text: str) -> str:
    left = len(text) - LONGEST
    return text if left <= 0 else f"{text[:LONGEST]} … ({left} more characters)"


def spoken(arguments: Json) -> str:
    return ", ".join(
        f"{key} {value if isinstance(value, str | int | float) else json.dumps(value)}"
        for key, value in arguments.items()
    )


def calls_of(transcript: Path, session: Any) -> tuple[list[Json], list[Any]]:
    """Every call with its answer and what the model said before it, and the steps that the calls led to.

    `frame` is the number of steps after the call, known by making all calls once more in a fresh session.
    """
    calls: list[Json] = []
    said: list[str] = []
    for line in transcript.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        if entry["role"] == "assistant" and entry.get("text"):
            said.append(entry["text"])
        if entry["role"] != "tool":
            continue
        session.call(ToolCall(entry["tool"], entry["arguments"]))
        answer = "\n".join(part.get("text", "(a picture)") for part in entry["content"])
        calls.append(
            {
                "tool": str(entry["tool"]),
                "with": short(spoken(entry["arguments"])),
                "answer": short(answer),
                "refused": entry["is_error"],
                "said": short("\n".join(said)),
                "frame": len(session.export()["steps"]),
            }
        )
        said = []
    return calls, session.export()["steps"]


def build(film: Json, record: Json, note: str, **more: Any) -> str:
    verdict = record["verdict"]
    told = {
        "who": record["model"].replace("_vs_", " and "),
        "task": record["task"].rpartition("/")[2],
        "passed": verdict["passed"],
        "summary": verdict["summary"],
        "checks": [{key: check[key] for key in ("name", "passed", "detail")} for check in verdict["checks"]],
        "calls": [],
        "games": [],
        **more,
    }
    # Without "<", nothing that a model said can close the script tag it sits in.
    facts = json.dumps(told).replace("<", "\\u003c")
    tags = [
        f'<script type="text/plain" id="film">{pack(json.dumps(film).encode())}</script>',
        f'<script type="application/json" id="attempt">{facts}</script>',
    ]
    page = assemble("\n".join(tags))
    return page.replace("<title>Deeproot film<", f"<title>{html.escape(note)}<", 1)


def page_of_calls(folder: Path, note: str, begin: Callable[[], Any], given: int = 0) -> str:
    """For a task that is played through tools. `begin()` gives a fresh session of the task."""
    record, run = read(folder)
    calls, steps = calls_of(folder / "transcript.jsonl", begin())
    played = [[action["name"], action["args"]] for action in run["actions"][given:]]
    # The clock can run out during a call. Its steps are in the record, and it has no answer.
    if played[: len(steps)] != steps:
        raise ValueError("the calls in the transcript do not lead to the recorded steps")
    return build(film_of(run["seed"], run["actions"], given), record, note, calls=calls)


def page_of_bots(folder: Path, note: str) -> str:
    """For a task whose agent wrote a bot. The replay holds its best game, and the verdict tells of all."""
    record, run = read(folder)
    games = record["verdict"]["metrics"]["games"]
    shown = max(range(len(games)), key=lambda n: (games[n]["milestones"], -games[n]["steps"]))
    if games[shown]["steps"] != len(run["actions"]):
        raise ValueError("the recorded game is not the best one of the verdict")
    film = film_of(run["seed"], run["actions"])
    if len(film["result"]["milestones"]) != games[shown]["milestones"]:
        raise ValueError("the recorded game does not end as the verdict says")
    wake = wake_of(film) if film.get("player_count") == 2 else None
    more = {} if wake is None else {"parts": two_parts(film, 0, ("bot 1", "bot 2"), begin=wake)}
    return build(film, record, note, games=games, shown=shown, **more)
