"""Anyone can grade a posted attempt again. Here the grader is a function, so no Docker is needed."""

import dataclasses
import json
import subprocess
from argparse import Namespace

import pytest

from core import cli, runner, tasks
from core.errors import UsageError
from core.rollouts import load_record
from core.tasks import REPO
from interfaces import PlayerModel, Verdict
from tests.conftest import play, write_json


@pytest.fixture
def grader(repo, monkeypatch):
    """Counts the lines of `/submission/moves.txt`. Three or more win."""

    def verify(image, submission, output, timeout):
        file = submission / "moves.txt"
        moves = len(file.read_text("utf-8").splitlines()) if file.is_file() else 0
        write_json(output / "verdict.json", Verdict(moves >= 3, min(1.0, moves / 3), f"{moves} moves"))
        if moves:
            write_json(output / "replay.json", play(repo.game, ["add"] * moves))

    monkeypatch.setattr(runner, "build", lambda task, role: role)
    monkeypatch.setattr(runner, "verify", verify)
    monkeypatch.setattr(cli.doctor, "require", lambda what: None)


def attempt(monkeypatch, tmp_path, task, moves):
    """A run whose agent handed in this many moves."""

    async def attempted(task, contestant, output):
        (output / "submission").mkdir()
        (output / "verdict").mkdir()
        (output / "submission" / "moves.txt").write_bytes(b"add\r\n" * moves)
        runner.verify("", output / "submission", output / "verdict", 1)
        verdict = Verdict.from_json(json.loads((output / "verdict" / "verdict.json").read_text("utf-8")))
        return runner.Result(runner.NO_ATTEMPT, verdict)

    monkeypatch.setattr(runner, "attempt", attempted)
    return runner.record_rollout(task, [PlayerModel("nobody")], tmp_path / "runs")


@pytest.mark.parametrize("moves", [1, 3])
def test_an_honest_record_is_confirmed(repo, grader, monkeypatch, tmp_path, capsys, moves):
    _, folder = attempt(monkeypatch, tmp_path, repo.task, moves)
    assert (folder / "submission" / "moves.txt").read_bytes() == b"add\r\n" * moves
    assert runner.differences(folder) == []
    before = (folder / "rollout.json").read_bytes()
    for given in (folder, folder.parent):
        assert cli.cmd_regrade(Namespace(run_folder=given, compare=True))
        assert "exactly what the record says" in capsys.readouterr().out
    assert (folder / "rollout.json").read_bytes() == before


def test_a_forged_verdict_is_found(repo, grader, monkeypatch, tmp_path, capsys):
    record, folder = attempt(monkeypatch, tmp_path, repo.task, 1)
    forged = Verdict(passed=True, reward=1.0, summary="3 moves")
    write_json(folder / "rollout.json", dataclasses.replace(record, verdict=forged))
    assert not cli.cmd_regrade(Namespace(run_folder=folder, compare=True))
    assert "passed is False, but the record says True" in capsys.readouterr().out


def test_a_replay_that_starts_later_is_found(repo, grader, monkeypatch, tmp_path):
    _, folder = attempt(monkeypatch, tmp_path, repo.task, 3)
    replay = json.loads((folder / "replay.json").read_text("utf-8"))
    replay["initial_state"], replay["steps"] = replay["steps"][1]["state"], replay["steps"][2:]
    (folder / "replay.json").write_text(json.dumps(replay), "utf-8")
    assert runner.differences(folder) == ["the replay is not the one that the grader makes"]
    (folder / "replay.json").unlink()
    assert runner.differences(folder) == ["only one of the grader and the record has a replay"]


def test_it_says_why_an_attempt_cannot_be_graded_again(repo, grader, monkeypatch, tmp_path):
    with pytest.raises(UsageError, match="cannot be graded again"):
        runner.differences(repo.rollout)
    _, folder = attempt(monkeypatch, tmp_path, repo.task, 3)
    (repo.task.directory / "instruction.md").write_text("Changed.", "utf-8")
    with pytest.raises(UsageError, match="has changed since"):
        runner.differences(folder)
    with pytest.raises(UsageError, match=r"no rollout\.json"):
        cli.cmd_regrade(Namespace(run_folder=tmp_path, compare=True))


def test_a_huge_submission_is_left_out_and_the_person_is_told(repo, grader, monkeypatch, tmp_path):
    monkeypatch.setattr(runner, "MAX_POSTED_BYTES", 8)
    record, folder = attempt(monkeypatch, tmp_path, repo.task, 3)
    assert not (folder / "submission").exists()
    assert load_record(folder) == record
    assert "nobody else can grade it again" in runner.finish_rollout(repo.task, record, folder, post=False)


def test_git_keeps_every_byte_and_every_file_of_a_submission():
    home = tasks.find_task("basic_play_test").rollouts.relative_to(REPO).as_posix() + "/model/run/submission"
    names = [
        f"{home}/{name}"
        for name in ("a.txt", "__pycache__/b.pyc", ".DS_Store", "runs/c", "x.local.y", "node_modules/d")
    ]
    ignored = subprocess.run(
        ["git", "check-ignore", "--no-index", *names], cwd=REPO, capture_output=True, text=True
    )
    assert ignored.stdout == ""
    text = subprocess.run(
        ["git", "check-attr", "text", *names], cwd=REPO, capture_output=True, text=True, check=True
    )
    assert text.stdout.count("text: unset") == len(names)
