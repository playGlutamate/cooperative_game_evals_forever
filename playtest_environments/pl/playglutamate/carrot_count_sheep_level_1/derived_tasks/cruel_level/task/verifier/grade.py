"""Find the shortest win of the submitted level, then play it on the real game."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from carrot_count_sheep.engine import parse_level
from carrot_count_sheep.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, CarrotCountSheepEnv

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict
from interfaces.serialization import JsonObject

JUDGE = Path(__file__).resolve().parent / "judge"
PASS_MOVES, FULL_MARKS_MOVES = 300, 600
MAX_BYTES = 1024
CAN_BE_WON = "the level can be won"
MOVES = {"U": "up", "D": "down", "L": "left", "R": "right"}


def read_level(path: Path) -> str | None:
    """None unless it is a small ordinary text file. Links could point at the verifier's own files."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
        return None
    try:
        return path.read_bytes().decode("ascii")
    except UnicodeDecodeError:
        return None


def solve(level: Path, judge: Path = JUDGE) -> tuple[str, int, str]:
    """The shortest win, how many positions it took to be sure, and what is wrong if there is no win."""
    done = subprocess.run([judge, level], capture_output=True, text=True)
    if done.returncode not in (0, 1):
        raise RuntimeError(f"the judge crashed ({done.returncode}): {done.stderr}")
    answer = json.loads(done.stdout)
    return answer.get("solution", ""), answer.get("positions", 0), answer.get("problem", "")


def comment(before: JsonObject, after: JsonObject, moves: int) -> str:
    """What a viewer should know at this moment. The agent made the level, but these are not its moves."""
    if after["moves"] == 1:
        return f"The judge plays the shortest win of the agent's level: {moves} moves."
    if len(after["penned"]) > len(before["penned"]):
        return f"Sheep {after['penned'][-1]} goes into the pen after {after['moves']} moves."
    if len(after["sheep"]) < len(before["sheep"]):
        return "Two sheep merge."
    return ""


def play(level: Path, solution: str) -> Replay:
    env = CarrotCountSheepEnv(level)
    initial = env.view()
    steps = []
    for letter in solution:
        action, before = Action(MOVES[letter]), env.view()
        env.step(action)
        after = env.view()
        steps.append(ReplayStep(action, after, comment(before, after, len(solution))))
    return Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, initial, tuple(steps), env.status())


def _nothing(problem: str) -> Verdict:
    check = Check(CAN_BE_WON, passed=False, detail=problem)
    return Verdict(passed=False, reward=0.0, summary=problem, checks=(check,))


def grade(level: Path, judge: Path = JUDGE) -> tuple[Verdict, Replay | None]:
    text = read_level(level)
    if text is None:
        solution, positions = "", 0
        problem = f"level.txt is missing, or is not a plain text file of at most {MAX_BYTES} bytes"
    else:
        solution, positions, problem = solve(level, judge)
    if problem or text is None:
        return _nothing(problem), None
    replay = play(level, solution)
    if replay.outcome is not Status.WON:
        raise RuntimeError("the judge and the game disagree about this level")
    count = len(solution)
    passed = count >= PASS_MOVES
    story = f"the shortest win takes {count} moves"
    checks = (
        Check(CAN_BE_WON, passed=True, detail=story),
        Check(f"no win is shorter than {PASS_MOVES} moves", passed, story),
    )
    metrics = {
        "moves": count,
        "positions_checked": positions,
        "sheep": len(parse_level(text).sheep),
        "solution": solution,
    }
    return Verdict(passed, round(min(1.0, count / FULL_MARKS_MOVES), 4), story, checks, metrics), replay


def main(level: Path = Path("/submission/level.txt"), output: Path = Path("/verdict")) -> None:
    verdict, replay = grade(level)
    if replay is not None:
        (output / "replay.json").write_text(json.dumps(replay.to_json()), encoding="utf-8")
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
