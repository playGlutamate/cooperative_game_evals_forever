"""Follows docs/first-task.md to the letter: every command, every edit, in the order of the page."""

import re
import shlex
import subprocess
import sys

from core import containers, tasks
from core.runner import check
from core.tasks import REPO, find_task
from tests.test_openai_agent import needs_docker
from tests.test_scaffold import empty, every_seed_can_be_won  # noqa: F401 - a fixture

PAGE = (REPO / "docs" / "first-task.md").read_text(encoding="utf-8")
FENCE = r"```\w*\n(.*?)```"
STEP = re.compile(
    rf"In `(?P<file>[^`]+)`, change this:\n\n{FENCE}\n\nto this:\n\n{FENCE}"
    rf"|Add this to the end of `(?P<longer>[^`]+)`:\n\n{FENCE}"
    r"|```bash\n(?P<commands>.*?)```",
    re.DOTALL,
)
# These need the whole repository or Docker. The tests below do their work in another way.
# Nothing here does what `run` does: it would start a model on somebody's account.
NOTE = ("uv run python -m core.cli run", "uv run python -m core.cli replay")
ELSEWHERE = (
    "uv sync",
    "uv run python -m core.cli doctor",
    "uv run python -m core.cli check",
    "uv run mypy",
    *NOTE,
)


def follow(root):
    """Returns what each command printed."""
    printed = {}
    for step in STEP.finditer(PAGE):
        if step["file"]:
            file = root / step["file"]
            text = file.read_text(encoding="utf-8")
            assert text.count(step[2]) == 1, f"{step['file']} has this once: {step[2]}"
            file.write_text(text.replace(step[2], step[3]), encoding="utf-8")
        elif step["longer"]:
            with (root / step["longer"]).open("a", encoding="utf-8") as file:
                file.write(step[5])
        else:
            for command in step["commands"].strip().replace(" && ", "\n").splitlines():
                if command.startswith(ELSEWHERE):
                    continue
                words = shlex.split(command)
                assert words[:2] == ["uv", "run"]
                words = words[3:] if words[2] == "python" else ["-m", *words[2:]]
                done = subprocess.run(
                    [sys.executable, *words], cwd=root, capture_output=True, encoding="utf-8"
                )
                assert done.returncode == 0, f"{command}\n{done.stdout}{done.stderr}"
                printed[command] = done.stdout
    return printed


def test_every_step_works_and_prints_what_the_page_says(empty):  # noqa: F811
    printed = follow(empty)
    said = "\n".join(printed.values())
    assert said.count("Created ") == 2 and '"found": 1' in said
    assert re.search(r"\d+ passed", said) and "failed" not in said
    assert "All checks passed!" in said and "1 file reformatted" in said
    assert "candle_walk\nok   same actions" in said
    prompt = find_task("win_candle_walk").instruction(0)
    assert "Your candle lasts for 25 moves" in prompt
    every_seed_can_be_won(empty, find_task("win_candle_walk").environment_dir, "CandleWalk")


def test_the_page_names_every_kind_of_step():
    names = ("file", "longer", "commands")
    kinds = [next(name for name in names if step[name]) for step in STEP.finditer(PAGE)]
    assert (kinds.count("file"), kinds.count("longer"), kinds.count("commands")) == (3, 1, 7)
    assert PAGE.count("```") == 2 * (3 * 2 + 1 + 7)


@needs_docker
def test_the_result_passes_check_in_the_real_containers(empty):  # noqa: F811
    assert containers.REPO == tasks.ENVIRONMENTS.parent == empty
    follow(empty)
    solved, nothing = check(find_task("win_candle_walk"))
    assert solved.passed and not nothing.passed and nothing.reward == 0
