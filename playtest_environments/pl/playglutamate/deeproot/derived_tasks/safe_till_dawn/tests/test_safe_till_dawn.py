"""The grader, the agent's own trials and the page of two films, without Docker."""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
BUILD = TASK.parent / "build_the_bot" / "task" / "verifier"
sys.path.insert(0, str(TASK.parents[1] / "environment"))
MODULES = {
    "dusk": "task/shared/dusk.py",
    "jail": "task/verifier/jail.py",
    "answers": "task/verifier/answers.py",
    "rules": "task/verifier/rules.py",
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def loaded():
    """Other tasks use some of these module names too, so they are given back."""
    before = {name: sys.modules.pop(name, None) for name in MODULES}
    found = {name: load(name, TASK / path) for name, path in MODULES.items()}
    found["verify"] = load("dawn_verify", TASK / "task/verifier/verify.py")
    found["page"] = load("dawn_page", TASK / "watch/page.py")
    for name, old in before.items():
        del sys.modules[name]
        if old:
            sys.modules[name] = old
    return found


def bot(loaded, name):
    return loaded["page"].load(TASK / "task" / name / "bot").act


@pytest.fixture
def play(loaded, monkeypatch):
    def run(act, seed=1):
        class Player:
            def __init__(self, seconds):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

            def ask(self, observation):
                return act(json.loads(json.dumps(observation)))

        monkeypatch.setattr(loaded["verify"], "Player", Player)
        return loaded["verify"].play(seed)

    return run


@pytest.fixture
def workspace(tmp_path):
    """The files as the Dockerfile lays them out."""
    for line in (TASK / "task/workspace/Dockerfile").read_text("utf-8").splitlines():
        if not line.startswith("COPY"):
            continue
        *sources, target = line.split()[1:]
        for source in map(REPOSITORY.joinpath, sources):
            to = tmp_path / target / (source.name if target.endswith("/") else "")
            to.parent.mkdir(exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, to, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copyfile(source, to)
    return tmp_path


def attempt(workspace, *args):
    command = [sys.executable, "try.py", *args]
    done = subprocess.run(command, cwd=workspace, capture_output=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_the_bots_do_on_the_hidden_worlds_what_the_page_says(loaded, play):
    verify, seeds = loaded["verify"], loaded["rules"].SEEDS
    readme = (TASK / "README.md").read_text("utf-8")
    for name, row in (("workspace", "The bot that the agent gets"), ("solution", "The solution")):
        verdict = verify.summarise([play(bot(loaded, name), seed) for seed in seeds])
        assert verdict.passed == (name == "solution")
        [line] = [line for line in readme.splitlines() if row in line and "|" in line]
        assert line.split("|")[3].strip(" *") == str(verdict.metrics["alive"])
        assert verdict.reward == round(verdict.metrics["alive"] / 30, 4)


def test_the_two_bots_differ_in_one_number():
    code = [
        [
            line
            for line in (TASK / "task" / name / "bot/bot.py").read_text("utf-8").splitlines()
            if "#" not in line
        ]
        for name in ("workspace", "solution")
    ]
    assert [pair for pair in zip(*code, strict=True) if pair[0] != pair[1]] == [
        ("        if self.ground - y < 2:", "        if self.ground - y < 3:")
    ]


def test_nonsense_becomes_waiting_and_a_crash_ends_the_night(loaded, play):
    def act(seen):
        if seen["step"] == 344:
            raise loaded["verify"].Stopped("enough")
        return [None, 7, {"name": "fly"}, {}][seen["step"] - 340]

    played = play(act)
    assert (played.game.step_count, played.replaced, played.problem) == (344, 4, "enough")
    assert not played.alive


def test_the_hidden_worlds_cannot_be_guessed(loaded, workspace):
    seeds = loaded["rules"].SEEDS
    assert len(set(seeds)) == len(seeds) == 30 and all(2**44 <= seed < 2**48 for seed in seeds)
    files = [p for p in workspace.rglob("*") if p.is_file()]
    assert not [p for p in files if re.search("solution|rules|verify", p.relative_to(workspace).as_posix())]
    text = "".join(p.read_text("utf-8") for p in files).replace("_", "")
    assert not any(str(seed) in text for seed in seeds)


@pytest.mark.parametrize("name", ["answers.py", "jail.py", "play_bot.py"])
def test_the_jail_is_that_of_the_other_bot_tasks(name):
    assert (TASK / "task/verifier" / name).read_text("utf-8") == (BUILD / name).read_text("utf-8")


def test_trials_show_the_mistake(workspace):
    assert "Alive in 0 of 3 worlds" in attempt(workspace, "--worlds", "3")
    story = attempt(workspace, "--seed", "1")
    assert "which stood 1 beside and 2 above the bot's feet" in story
    assert "nothing to fix it to" in story and "@" in story
    shutil.copyfile(TASK / "task/solution/bot/bot.py", workspace / "bot/bot.py")
    assert "Alive in 3 of 3 worlds" in attempt(workspace, "--worlds", "3")
    (workspace / "bot/bot.py").write_text("import deeproot\n", "utf-8")
    assert "No module named 'deeproot'" in attempt(workspace, "--seed", "1")


def test_the_page_shows_the_night_before_and_after(loaded, play, tmp_path):
    verify, seed = loaded["verify"], loaded["rules"].SEEDS[0]
    played = play(bot(loaded, "solution"), seed)
    record = {"verdict": verify.summarise([played]).to_json()}
    (tmp_path / "rollout.json").write_text(json.dumps(record), "utf-8")
    (tmp_path / "replay.json").write_text(json.dumps(verify.replay(seed, played).to_json()), "utf-8")
    html = loaded["page"].page_of(tmp_path, "</script>")
    told = json.loads(re.search(r'id="facts-data">(.*?)</script>', html, re.S)[1])
    assert told["title"] == "</script>" and told["said"].startswith("Not passed: alive at sunrise in 1 of 1")
    [before, after] = told["nights"]
    assert (before["name"], after) == ("Before", {"name": "After", "ending": "alive at sunrise"})
    assert before["ending"].startswith("killed by a husk at step")
    assert html.count('type="text/plain" id="film-') == 2 and html.count('id="play"') == 1
    assert "src=" not in html.replace("img-src", "")  # everything is inside


def test_the_prompt_names_the_mark(loaded):
    needed = f"at least {loaded['rules'].NIGHTS_NEEDED} of 30"
    assert all(needed in (TASK / page).read_text("utf-8") for page in ("README.md", "task/instruction.md"))
