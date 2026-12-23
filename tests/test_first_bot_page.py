"""Follows docs/first-bot.md to the letter, and holds every number on the page against what is printed."""

import importlib.util
import re
import shlex
import subprocess
import sys

import pytest

from core.tasks import REPO

PAGE = (REPO / "docs" / "first-bot.md").read_text(encoding="utf-8")
FENCE = r"```\w*\n(.*?)```"
STEP = re.compile(
    rf"Create `(?P<new>[^`]+)` with this[^\n]*:\n\n{FENCE}"
    rf"|In `(?P<file>[^`]+)`, change this:\n\n{FENCE}\n\nto this:\n\n{FENCE}"
    r"|```bash\n(?P<commands>.*?)```",
    re.DOTALL,
)
BOT = "my_bot.local.py"


SCRIPT = REPO / "playtest_environments/pl/playglutamate/wickerwood/first_bot/try_bot.py"


@pytest.fixture(scope="module")
def home(tmp_path_factory):
    return tmp_path_factory.mktemp("first_bot")


@pytest.fixture(scope="module")
def printed(home):
    """What each command printed, in order. The person's own file goes to a folder of its own."""
    said = []
    for step in STEP.finditer(PAGE):
        if step["new"]:
            assert step["new"] == BOT
            (home / BOT).write_text(step[2], encoding="utf-8")
        elif step["file"]:
            text = (home / BOT).read_text(encoding="utf-8")
            assert step["file"] == BOT
            assert text.count(step[4]) == 1
            (home / BOT).write_text(text.replace(step[4], step[5]), encoding="utf-8")
        else:
            for command in step["commands"].strip().splitlines():
                if command.startswith("uv sync"):
                    continue
                words = shlex.split(command)
                assert words[:3] == ["uv", "run", "python"]
                words = [str(REPO / w) if w.startswith("playtest") else w for w in words[3:]]
                where = REPO if words[0] == "-m" else home
                done = subprocess.run(
                    [sys.executable, *words], cwd=where, capture_output=True, encoding="utf-8"
                )
                assert done.returncode == 0, f"{command}\n{done.stdout}{done.stderr}"
                said.append(done.stdout)
    return said


def test_the_page_has_every_kind_of_step():
    kinds = [next(k for k in ("new", "file", "commands") if step[k]) for step in STEP.finditer(PAGE)]
    assert (kinds.count("new"), kinds.count("file"), kinds.count("commands")) == (2, 2, 7)


def test_every_step_prints_what_the_page_says(printed):
    game, nothing, hits, lost, guards, many, ten = printed
    assert "Pick one:" in game
    assert nothing.endswith("Lost: 0 of 20 floors cleared\n")
    shown = re.search(r"You should see:\n\n```\n(.*?)```", PAGE, re.DOTALL)[1]
    assert all(line in hits.splitlines() for line in shown.splitlines())
    assert "lost in: " in hits
    last_turn = lost.splitlines()[-2]
    assert "left in hand Bark Up, Windfall, Frostbite; guard 0 against blows of 20" in last_turn
    assert "bark 9," in last_turn
    assert "Nest; guard 0 against" in lost.splitlines()[-4]
    assert guards.startswith(f"{BOT}: 9.0 of 20 floors on average")
    assert guards.splitlines()[-1].endswith(
        "1.1 floors more than greedy, give or take 1.6: too close to tell. Try more woods"
    )
    assert many.splitlines()[-1].endswith("1.0 floors more than greedy, give or take 0.5: a real difference")
    assert "less than greedy" in ten.splitlines()[-1]


def test_how_often_ten_woods_mislead(printed, home, monkeypatch):
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location("try_bot", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "try_bot", script)
    spec.loader.exec_module(script)
    mine, greedy = (
        [script.walk(seed, start(seed)).game.floors_cleared for seed in range(1, 401)]
        for start in (script.load(str(home / BOT)), script.load("greedy"))
    )
    worse = sum(sum(mine[i : i + 10]) < sum(greedy[i : i + 10]) for i in range(0, 400, 10))
    assert f"in {worse} of the 40" in " ".join(PAGE.split())


def test_a_wrong_name_or_range_is_explained():
    for words, answer in (
        (["no.py", "--seed", "1"], "no bot called no.py"),
        (["greedy", "--seeds", "5"], "1-50"),
    ):
        done = subprocess.run([sys.executable, str(SCRIPT), *words], capture_output=True, encoding="utf-8")
        assert done.returncode != 0
        assert answer in done.stderr
        assert "Traceback" not in done.stderr
