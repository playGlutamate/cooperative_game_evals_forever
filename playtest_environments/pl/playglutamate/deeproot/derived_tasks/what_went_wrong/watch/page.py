"""An attempt at this task: for each run, the order given and the true one, and both endings."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent / "task"
sys.path.insert(0, str(HERE.parents[2] / "environment" / "web"))

from answer_page import answer_of, build, picture, read  # noqa: E402

TRUTH = TASK / "verifier" / "truth.json"


def page_of(folder: Path, note: str) -> str:
    truth, answer = json.loads(TRUTH.read_text(encoding="utf-8")), answer_of(folder)
    runs = []
    for name, true in truth.items():
        files = {letter: TASK / "workspace" / "pictures" / name / f"{letter}.jpg" for letter in true["order"]}
        given = answer.get(name)
        # Upper and lower case count as the same, as in the grader.
        if given:
            given = {"order": given["order"].upper(), "ended_by": given["ended_by"].lower()}
        pictures = {letter: picture(file) for letter, file in files.items()}
        runs.append({"name": name, "true": true, "given": given, "pictures": pictures})
    return build(read(folder), note, HERE / "page.js", runs=runs)
