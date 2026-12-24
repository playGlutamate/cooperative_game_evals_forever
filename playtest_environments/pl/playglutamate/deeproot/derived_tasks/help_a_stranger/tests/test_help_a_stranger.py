"""The fight, the strangers, the grader and the agent's own trials, without Docker."""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parents[1]
GAME = TASK.parents[1]
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
BUILD = GAME / "derived_tasks" / "build_the_bot" / "task" / "verifier"
sys.path.insert(0, str(GAME / "environment"))
MODULES = {
    "fighter": "shared/fighter.py",
    "strangers": "shared/strangers.py",
    "worm": "workspace/bot/worm.py",
    "planner": "workspace/bot/planner.py",
    "reader": "solution/bot/reader.py",
    "jail": "verifier/jail.py",
    "answers": "verifier/answers.py",
    "hidden": "verifier/hidden.py",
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
    found = {name: load(name, TASK / "task" / path) for name, path in MODULES.items()}
    found["verify"] = load("stranger_verify", TASK / "task/verifier/verify.py")
    found["partners"] = load("some_partners", TASK / "baselines/partners.py")
    found["solution"] = load("stranger_solution", TASK / "task/solution/bot/bot.py")
    found["example"] = load("stranger_example", TASK / "task/workspace/bot/bot.py")
    for name, old in before.items():
        del sys.modules[name]
        if old:
            sys.modules[name] = old
    return found


@pytest.fixture
def play(loaded, monkeypatch):
    def run(bot, number=0):
        class Player:
            def __init__(self, seconds):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

            def ask(self, observation):
                return bot.act(json.loads(json.dumps(observation)))

        monkeypatch.setattr(loaded["verify"], "Player", Player)
        return loaded["verify"].play(number)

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


def test_every_fight_begins_in_the_lair_with_the_worm_about_to_wake(loaded):
    begin = loaded["strangers"].begin
    for seed in range(30):
        game = begin(seed)
        x, _, z = game.world.lair
        assert game.galls_left == 0 and game.milestones[-1] == "rootworld"
        for p in game.players:
            assert (p.health, len(p.worn)) == (20, 3) and abs(p.x - x) + abs(p.z - z) <= 8
        for _ in range(4):
            for player in (0, 1):
                game.step("wait", {}, player)
        assert game.boss
        assert game.to_json() == game.from_json(game.to_json()).to_json()
    assert begin(3).to_json() == begin(3).to_json()


@pytest.mark.parametrize("partner", ["Absent", "example"])
def test_no_stranger_kills_the_worm_alone(loaded, play, partner):
    """The rule of the game that makes helping the only way: no blow lands on a closed shell."""
    for number in range(12):
        bot = loaded["example"].Bot() if partner == "example" else loaded["partners"].Absent()
        played = play(bot, number)
        worm = [m.health for m in played.game.mobs if m.kind == "gnaw"]
        assert not loaded["strangers"].won(played.game)
        if partner == "Absent":
            assert worm == [200]


def test_the_solution_wins_and_the_fight_can_be_seen_again(loaded, play):
    won = [n for n in range(12) if loaded["strangers"].won(play(loaded["solution"].Bot(), n).game)]
    assert len(won) >= 9
    played = play(loaded["solution"].Bot(), won[0])
    assert (played.problem, played.dead, played.replaced) == ("", "", 0)
    recording = loaded["verify"].replay(loaded["hidden"].SEEDS[won[0]], played)
    assert recording.outcome == "won" and recording.steps[-1].state == played.game.to_json()


def test_the_solution_answers_the_same_words_and_deeds_the_same_way(loaded, play):
    first, again = (play(loaded["solution"].Bot(), 7) for _ in range(2))
    assert first.actions == again.actions


def test_the_mark_and_the_score(loaded, play):
    verify, hidden = loaded["verify"], loaded["hidden"]
    lost = play(loaded["partners"].Absent(), 0)
    won = next(p for p in (play(loaded["solution"].Bot(), n) for n in range(12)) if not p.dead)
    needed, count = hidden.WINS_NEEDED, len(hidden.SEEDS)
    assert verify.summarise([won] * needed + [lost] * (count - needed)).passed
    almost = verify.summarise([won] * (needed - 1) + [lost] * (count - needed + 1))
    assert not almost.passed and almost.reward == round((needed - 1) / count, 4)
    assert verify.summarise([lost] * count).reward == 0


def test_the_planner_does_not_crash_when_the_head_of_the_worm_is_out_of_sight(loaded):
    """Creatures are seen up to 16 blocks away. So the tail can be in sight while the head is not."""
    game, planner = loaded["strangers"].begin(1), loaded["planner"].Planner()
    planner.plan = planner.with_the_sword
    without = 0
    for step in range(60):
        seen = json.loads(json.dumps(game.observe(0)))
        if step % 3 == 2:
            seen["mobs"] = [m for m in seen["mobs"] if m["kind"] != "gnaw"]
            without += any(m["kind"] == "gnaw_segment" for m in seen["mobs"])
        action = planner.act(seen)
        # A piece of its body is not taken for the head: the planner works out where that is.
        if head := next((m for m in game.mobs if m.kind == "gnaw"), None):
            assert planner.state[4][0] == (head.x, head.y, head.z)
            assert planner.head or action["name"] != "attack"
        game.step(action["name"], action.get("args"), 0)
        game.step("wait", {}, 1)
    assert without > 10


def test_nonsense_becomes_waiting(loaded, play):
    class Odd:
        def act(self, seen):
            if seen["step"] == 5:
                raise loaded["verify"].Stopped("enough")
            return [None, 7, {"name": "fly"}, {"name": "hold", "args": {"say": "x" * 70}}, {}][seen["step"]]

    played = play(Odd())
    assert (played.game.step_count, played.replaced, played.problem) == (5, 5, "enough")


def test_the_hidden_worlds_and_strangers(loaded):
    hidden, strangers = loaded["hidden"], loaded["strangers"]
    assert len(set(hidden.SEEDS)) == len(hidden.SEEDS) == 12 * len(hidden.HIDDEN) == 144
    assert all(2**44 <= seed < 2**48 for seed in hidden.SEEDS)
    assert {seed % 2 for seed in hidden.SEEDS} == {0, 1}  # the partner sits on either side
    assert not set(hidden.HIDDEN.values()) & set(strangers.OPEN.values())


@pytest.mark.parametrize("name", ["answers.py", "jail.py", "play_bot.py"])
def test_the_jail_is_that_of_the_other_bot_tasks(name):
    assert (TASK / "task/verifier" / name).read_text("utf-8") == (BUILD / name).read_text("utf-8")


def test_the_agent_gets_no_solution_hidden_stranger_or_film(loaded, workspace):
    files = [p.relative_to(workspace).as_posix() for p in workspace.rglob("*") if p.is_file()]
    assert {"bot/bot.py", "bot/fighter.py", "trial/strangers.py"} <= set(files)
    assert not [f for f in files if re.search("solution|film.*json|hidden|verify|baseline", f)]
    text = "".join((workspace / f).read_text("utf-8") for f in files)
    assert not any(str(seed) in text.replace("_", "") for seed in loaded["hidden"].SEEDS)
    assert not [c for c in loaded["hidden"].HIDDEN.values() if f"class {c.__name__}" in text]


def test_trials_tell_who_won_and_why(workspace):
    said = attempt(workspace, "--fights", "2")
    assert "striker: won 0 of 2" in said and "Won 0 of 6" in said
    shutil.copytree(TASK / "task/solution/bot", workspace / "bot", dirs_exist_ok=True)
    story = attempt(workspace, "--stranger", "holder", "--seed", "3")
    assert "I hold the root" in story and "World 3 with the holder: won" in story
    assert "world 1:" not in attempt(workspace, "--fights", "2", "--first", "3")


@pytest.mark.parametrize("name", ["fighter.py", "planner.py", "worm.py"])
def test_the_solution_has_the_hands_that_the_agent_gets(workspace, name):
    """So the solution shows what understanding the stranger adds, and nothing else."""
    assert (workspace / "bot" / name).read_text("utf-8") == (TASK / "task/solution/bot" / name).read_text(
        "utf-8"
    )


def test_a_bot_that_crashes_or_imports_the_game_is_told_why(workspace):
    (workspace / "bot/bot.py").write_text("import deeproot\n", "utf-8")
    assert "No module named 'deeproot'" in attempt(workspace, "--fights", "1")
    (workspace / "bot/bot.py").write_text(
        "class Bot:\n    def act(self, seen):\n        return 1 / 0\n", "utf-8"
    )
    story = attempt(workspace, "--seed", "1")
    assert "line 3, in act" in story and "ZeroDivisionError" in story


def test_the_pages_name_the_real_numbers(loaded):
    hidden, strangers = loaded["hidden"], loaded["strangers"]
    text = " ".join((TASK / "task/instruction.md").read_text("utf-8").split())
    assert f"pass with {hidden.WINS_NEEDED} wins" in text and f"plays {len(hidden.SEEDS)} fights" in text
    assert f"within {strangers.STEPS} steps" in text and f"{strangers.SECONDS:.0f} seconds" in text
    assert f"{hidden.WINS_NEEDED} of 144" in (TASK / "README.md").read_text("utf-8")


def test_the_page_of_an_attempt_shows_the_best_fight(loaded, play, tmp_path):
    verify, names = loaded["verify"], ("fighter", "strangers", "page")
    played = [play(loaded["solution"].Bot(), n) for n in range(4)]
    best = max(range(4), key=lambda n: played[n].rank)
    recording = verify.replay(loaded["hidden"].SEEDS[best], played[best])
    record = {"model": "nobody", "task": "a/b/c", "verdict": verify.summarise(played).to_json()}
    (tmp_path / "rollout.json").write_text(json.dumps(record), "utf-8")
    (tmp_path / "replay.json").write_text(json.dumps(recording.to_json()), "utf-8")
    before = {name: sys.modules.pop(name, None) for name in names}
    page = load("stranger_page", TASK / "watch/page.py")
    for name, old in before.items():
        sys.modules.pop(name, None)
        if old:
            sys.modules[name] = old
    html = page.page_of(tmp_path, "An attempt")
    assert "slow striker" in html and "An attempt" in html
    told = json.loads(re.search(r'id="attempt">(.*?)</script>', html, re.S)[1])
    assert told["parts"]["seats"][0] == played[best].seat and told["parts"]["won"]
    assert told["parts"]["end"] == len(played[best].actions)
    assert told["parts"]["turns"][0]["fits"], "the solution finds its part"
    assert sum(len(row["fights"]) for row in told["beside"]) == 4
    assert [f["shown"] for row in told["beside"] for f in row["fights"]].count(True) == 1
    assert told["habit"][0] == played[best].stranger.replace("_", " ") and told["habit"][1]
