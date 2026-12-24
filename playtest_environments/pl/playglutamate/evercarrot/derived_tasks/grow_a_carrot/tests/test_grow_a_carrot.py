"""The carrots of the grader and the agent's own looks, without Docker. Nothing is trained here."""

import importlib.util
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

TASK = Path(__file__).resolve().parents[1]
REPOSITORY = next(p for p in TASK.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(TASK.parents[1] / "environment"), str(REPOSITORY)]

from evercarrot import field as world  # noqa: E402
from evercarrot.picture import carrot, error  # noqa: E402

SOLUTION = TASK / "task/solution/net.json"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def trial():
    module = load("trial", TASK / "task/shared/trial.py")
    yield module
    del sys.modules["trial"]


@pytest.fixture(scope="module")
def verify(trial):
    load("hidden", TASK / "task/verifier/hidden.py")
    module = load("carrot_verify", TASK / "task/verifier/verify.py")
    del sys.modules["hidden"]
    return module


@pytest.fixture
def workspace(tmp_path):
    """The files as the Dockerfile lays them out."""
    for line in (TASK / "task/workspace/Dockerfile").read_text("utf-8").splitlines():
        if line.startswith("COPY"):
            *sources, target = line.split()[1:]
            (tmp_path / target).mkdir(exist_ok=True)
            for source in map(REPOSITORY.joinpath, sources):
                shutil.copyfile(source, tmp_path / target / source.name)
    return tmp_path


def look(workspace, *args):
    return subprocess.run(
        [sys.executable, "look.py", *args], cwd=workspace, capture_output=True, encoding="utf-8",
        timeout=300, env={"PYTHONPATH": str(workspace), "PATH": ""},
    )  # fmt: skip


def grade(verify, tmp_path, text):
    file = tmp_path / "net.json"
    file.write_text(text, "utf-8")
    return verify.grade(file)


ZEROS = [0] * (world.NUMBERS - 1)


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("", "not JSON"), ("[" * 100_000, "not JSON"), ("{}", "not one list"), ("null", "not one list"),
        ("[1, 2]", "not one list"), (json.dumps(ZEROS), "not one list"),
        (json.dumps([[0] * 3136]), "not one list"),
        (json.dumps([*ZEROS, "1"]), "no number"), (json.dumps([*ZEROS, True]), "no number"),
        (json.dumps([*ZEROS, None]), "no number"), (json.dumps([*ZEROS, math.nan]), "no number"),
        (json.dumps([*ZEROS, math.inf]), "no number"), (json.dumps([*ZEROS, 1e7]), "no number"),
        (json.dumps([*ZEROS, 10**400]), "no number"),
        (json.dumps([*ZEROS, 0]) + " " * 1_000_000, "larger than"),
    ],
)  # fmt: skip
def test_what_is_no_net_gets_a_clear_sentence(verify, tmp_path, text, why):
    verdict, shown = grade(verify, tmp_path, text)
    assert (verdict.passed, verdict.reward, shown) == (False, 0.0, None)
    assert "net.json" in verdict.summary
    assert why in verdict.summary


def test_a_missing_file_and_a_link_are_no_net(verify, tmp_path):
    assert "missing" in verify.grade(tmp_path / "net.json")[0].summary
    (tmp_path / "net.json").symlink_to(SOLUTION)
    assert "missing" in verify.grade(tmp_path / "net.json")[0].summary


def test_the_solution_passes(verify, tmp_path):
    verdict, shown = grade(verify, tmp_path, SOLUTION.read_text("utf-8"))
    assert verdict.passed, verdict.summary
    assert verdict.reward == 1.0
    assert len(shown["net"]) == world.NUMBERS
    assert len(shown["carrots"]) == 6


@pytest.mark.parametrize("value", [0, 1e6, -1e6])
def test_an_empty_or_a_full_field_earns_nothing(verify, tmp_path, value):
    verdict, _ = grade(verify, tmp_path, json.dumps([*ZEROS, 0] if not value else [value] * world.NUMBERS))
    assert not verdict.passed
    assert verdict.reward == 0.0


def test_one_oval_earns_nothing_and_a_carrot_without_a_face_does_not_pass(trial):
    wanted, (rows, columns) = carrot(), np.mgrid[:24, :24]
    best = 1.0
    for tall in np.arange(6, 10, 0.5):
        for wide in np.arange(4, 8, 0.5):
            inside = ((rows - 11) / tall) ** 2 + ((columns - 11) / wide) ** 2 <= 1
            oval = np.zeros_like(wanted)
            oval[inside] = wanted[inside].mean(0)
            best = min(best, error(oval))
    assert best > 10 * trial.MARK
    solid = wanted[..., 3] > 0
    plain = np.zeros_like(wanted)
    for part in (solid & (rows < 9), solid & (rows >= 9)):  # green above, orange below, no eyes and no mouth
        plain[part] = wanted[part].mean(0)
    assert error(plain) > trial.MARK


def test_the_hidden_bites_all_hurt_and_none_kills(verify):
    whole = np.concatenate([carrot() * world.ONE, np.zeros((24, 24, 8))], -1)
    assert len(verify.CARROTS) == len({seed for seed, _ in verify.CARROTS}) == 40
    for _, bitten in verify.CARROTS:
        left = bitten.of(whole)
        assert error(world.colours(left)) > 0.004
        assert (left[..., world.SOLID] > 0).sum() > 20


def test_the_agent_gets_no_hidden_carrot_and_no_solution(verify, workspace):
    files = sorted(p.relative_to(workspace).as_posix() for p in workspace.rglob("*") if p.is_file())
    assert files == [
        "evercarrot/__init__.py", "evercarrot/field.py", "evercarrot/picture.py", "look.py", "net.json",
        "trial.py",
    ]  # fmt: skip
    text = "".join((workspace / name).read_text("utf-8") for name in files)
    assert not any(str(seed) in text for seed, _ in verify.CARROTS)
    assert set(json.loads((workspace / "net.json").read_text("utf-8"))) == {0}


def test_a_look_measures_and_draws(workspace):
    said = look(workspace).stdout
    assert "An empty field has 0.1313" in said
    assert said.count(" 0 of 12 right") == 3
    assert (workspace / "look.png").read_bytes().startswith(b"\x89PNG")
    (workspace / "bad.json").write_text("[1]", "utf-8")
    assert "bad.json is not one list of 3136 numbers" in look(workspace, "bad.json").stderr


def test_the_prompt_names_the_real_numbers(verify, trial):
    text = " ".join((TASK / "task/instruction.md").read_text("utf-8").split())
    assert f"when its error is {trial.MARK:g} or less" in text
    needed = {look: needed for look, (_, needed) in trial.count([(0.0, 0.0, 0.0)] * 40).items()}
    assert needed == {"grown": 32, "stayed": 32, "healed": 16}
    assert "At least 32 of the 40 must be right" in text
    assert "Again at least 32" in text
    assert "At least 16 must be right" in text
    assert f"{world.NUMBERS:,} numbers" in text
    assert f"{len(verify.CARROTS)} hidden carrots" in text
    assert f"after {trial.GROWN} steps" in text
    assert f"after {trial.STAYED} steps" in text


def test_every_part_counts_by_itself(verify, tmp_path, monkeypatch):
    """Carrots that grow and stay but never heal earn two thirds, and do not pass."""
    zeros = json.dumps([*ZEROS, 0])
    lives = iter([(0.002, 0.001, 0.0021)] * 40)
    monkeypatch.setattr(verify, "live", lambda *_: next(lives))
    verdict, _ = grade(verify, tmp_path, zeros)
    assert (verdict.passed, verdict.reward) == (False, 0.6667)
    assert [check.passed for check in verdict.checks] == [True, True, False]
    lives = iter([(0.0, 0.0, 0.0)] * 16 + [(0.0, 0.0, 1.0)] * 16 + [(1.0, 1.0, 1.0)] * 8)
    verdict, _ = grade(verify, tmp_path, zeros)
    assert (verdict.passed, verdict.reward) == (True, 1.0)
