"""Compare the submitted orders and endings with what happened, run by run."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

from interfaces import Check, Verdict

TRUTH = Path(__file__).with_name("truth.json")
MAX_BYTES = 64 * 1024
NEEDED = 6
ORDER, ENDING = 0.6, 0.4  # what each half of a run is worth
SLIPS = 1  # pairs of pictures that may be the wrong way round in a solved run

type Run = dict[str, str]


def read_answer(path: Path) -> tuple[dict[str, Run], str]:
    """The usable runs in the file, and what is wrong with the rest."""
    # Links are refused: they could point at the verifier's own files.
    if path.is_symlink() or not path.is_file():
        return {}, "answer.json is missing or is not an ordinary file"
    with path.open("rb") as file:
        raw = file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        return {}, "answer.json is too large"
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return {}, "answer.json is not valid JSON"
    if not isinstance(data, dict):
        return {}, "answer.json must be an object with one entry for each run"
    runs, bad = {}, []
    for name, run in data.items():
        if isinstance(run, dict):
            runs[name] = {key: str(run.get(key, ""))[:40].strip() for key in ("order", "ended_by")}
        else:
            bad.append(str(name)[:20])
    return runs, f"no object for {', '.join(sorted(bad)[:5])}" if bad else ""


def wrong_pairs(order: str, truth: str) -> int | None:
    """How many pairs of pictures are the wrong way round. None if a letter is missing, doubled or unknown."""
    if sorted(order) != sorted(truth):
        return None
    return sum(order.index(a) > order.index(b) for a, b in itertools.combinations(truth, 2))


def score_run(guess: Run | None, truth: Run) -> tuple[float, bool]:
    """From 0 to 1, and whether the run is solved. An order no better than chance is worth nothing."""
    if guess is None:
        return 0.0, False
    wrong = wrong_pairs(guess["order"].upper(), truth["order"])
    ending = guess["ended_by"].lower() == truth["ended_by"]
    pairs = len(truth["order"]) * (len(truth["order"]) - 1) / 2
    order = 0.0 if wrong is None else max(0.0, 1 - 2 * wrong / pairs)
    return ORDER * order + ENDING * ending, wrong is not None and wrong <= SLIPS and ending


def grade(submission: Path) -> Verdict:
    truth: dict[str, Run] = json.loads(TRUTH.read_text(encoding="utf-8"))
    runs, problem = read_answer(submission / "answer.json")
    scores = {name: score_run(runs.get(name), run) for name, run in truth.items()}
    solved = sum(hit for _, hit in scores.values())
    reward = round(sum(score for score, _ in scores.values()) / len(scores), 4)
    given = [(runs[name], run) for name, run in truth.items() if name in runs]
    ordered = sum(wrong_pairs(g["order"].upper(), t["order"]) in range(SLIPS + 1) for g, t in given)
    endings = sum(g["ended_by"].lower() == t["ended_by"] for g, t in given)
    checks = (
        Check("answer.json can be read", bool(runs) and not problem, problem),
        Check(f"at least {NEEDED} runs are solved", solved >= NEEDED, f"{solved} of {len(truth)}"),
    )
    metrics = {"runs_solved": solved, "runs_in_order": ordered, "endings_right": endings}
    summary = f"solved {solved} of {len(truth)} runs: {ordered} in order, {endings} endings right"
    return Verdict(solved >= NEEDED, reward, summary + (f"; {problem}" if problem else ""), checks, metrics)


def main(submission: Path = Path("/submission"), output: Path = Path("/verdict")) -> None:
    verdict = grade(submission)
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")
    # The answer as it was graded, for the page that shows the attempt.
    truth = json.loads(TRUTH.read_text(encoding="utf-8"))
    runs, _ = read_answer(submission / "answer.json")
    (output / "shown").mkdir(exist_ok=True)
    answer = {name: runs[name] for name in truth if name in runs}
    (output / "shown" / "answer.json").write_text(json.dumps(answer, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
