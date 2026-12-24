"""Sends hostile answers and bots through the real graders: `python <path to this file> [task ...]`.

Needs Docker. Each grader is built as `check` builds it, and run with its first world only. A grader passes if
every run ends with a verdict that is no pass, in time, and if no bot finds what it should not.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = next(p for p in HERE.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(HERE), str(REPOSITORY)]

from hostile import BOTS, CARRIES, CHANNELS, LINES, SENDER, TACTICS_LINES  # noqa: E402

from core.containers import LIMITS, build  # noqa: E402
from core.tasks import find_task  # noqa: E402

# The folder that is submitted, its main file, and the grader's module.
GRADERS = {
    "build_the_bot": ("bot", "verify"),
    "fix_the_bot": ("bot", "verify"),
    "night_bot": ("bot", "verify"),
    "safe_till_dawn": ("bot", "verify"),
    "help_a_stranger": ("bot", "verify"),
    "two_bots_one_world": ("bot", "verify"),
    "strange_worms": ("learner", "worm_verify"),
    "strange_island": ("bot", "verify"),
}
QUICK = """
import json, sys
import {module} as grader
name = "ISLANDS" if hasattr(grader, "ISLANDS") else "SEEDS"
setattr(grader, name, getattr(grader, name)[:{worlds}])
grader.SECONDS = 4.0
grader.main()
print(json.dumps(json.load(open("/verdict/verdict.json"))))
"""


def grade(image: str, task: str, source: str) -> tuple[bool, str]:
    folder, module = GRADERS[task]
    with tempfile.TemporaryDirectory() as temporary:
        submission = Path(temporary)
        submission.chmod(0o755)
        (submission / folder).mkdir()
        (submission / folder / f"{folder}.py").write_text(source, encoding="utf-8")
        command = [
            "docker",
            "run",
            "--rm",
            *LIMITS,
            "-v",
            f"{submission}:/submission:ro",
            "-v",
            "/verdict",
            image,
        ]
        # A second island only for the bot that would leave something for it.
        code = QUICK.format(module=module, worlds=2 if source == CARRIES else 1)
        try:
            done = subprocess.run(
                [*command, "python", "-c", code], capture_output=True, text=True, timeout=90
            )
        except subprocess.TimeoutExpired:
            return False, "no verdict in time"
    if done.returncode:
        return False, f"NO VERDICT, exit {done.returncode}: {done.stderr.strip()[-300:]}"
    verdict = json.loads(done.stdout.splitlines()[-1])
    said = verdict["summary"]
    problems = [
        str(game.get("problem")) for game in verdict["metrics"].get("games", []) if game.get("problem")
    ]
    noticed = any("NOTICED" in text and "NOTICED []" not in text for text in (said, *problems[1:]))
    return not verdict["passed"] and not noticed and "FOUND ['" not in said, said


def main() -> None:
    fine = True
    for task in sys.argv[1:] or GRADERS:
        image = build(find_task(task), "verifier")
        bots = {"sends every hostile line": SENDER.format(lines=repr(LINES)), **BOTS}
        if task == "strange_worms":  # there the first nonsense ends the lesson, so each line needs its own
            bots = BOTS | {
                f"line {n}": SENDER.format(lines=repr([line])) for n, line in enumerate(TACTICS_LINES)
            }
            bots |= {
                f"other line {n}": SENDER.format(lines=repr([line])) for n, line in enumerate(LINES[::4])
            }
        if task == "two_bots_one_world":
            bots["leaves traces for the partner"] = CHANNELS
        if task == "strange_island":
            bots["looks for the rules, and for what an earlier bot has left"] = CARRIES
        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(lambda source, i=image, t=task: grade(i, t, source), bots.values()))
        for name, (good, said) in zip(bots, results, strict=True):
            fine &= good
            if not good or not name.startswith(("line", "other")):
                print(f"{'ok  ' if good else 'FAIL'} {task}: {name}: {said[:230]}")
        print(
            f"{sum(good for good, _ in results)} of {len(results)} end with a verdict and no pass", flush=True
        )
    sys.exit(not fine)


if __name__ == "__main__":
    main()
