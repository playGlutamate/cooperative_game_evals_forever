"""Anyone can grade a posted attempt again. Here the grader is a function, so no Docker is needed."""

import contextlib
import dataclasses
import hashlib
import io
import json
import os
import shutil
import tarfile
from argparse import Namespace

import pytest

from core import cli, rollouts, runner, submissions, tasks
from core.affected import changed_attempts
from core.errors import UsageError
from core.plan import make_plan
from core.rollouts import check_rollout, load_record, scan_private
from core.submissions import SUBMISSION, TOO_LARGE, contents, is_as_packed, pack, unpack
from interfaces import Check, PlayerModel, Verdict
from playtester.containers.files import keep_plain_files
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


def posted_as(task, record, made):
    return shutil.copytree(made, task.rollouts / record.model / record.run_id)


@pytest.mark.parametrize("moves", [1, 3])
def test_an_honest_record_is_confirmed(repo, grader, monkeypatch, tmp_path, capsys, moves):
    _, folder = attempt(monkeypatch, tmp_path, repo.task, moves)
    assert dict(contents(folder / SUBMISSION)) == {"moves.txt": b"add\r\n" * moves}
    assert runner.differences(folder) == []
    before = (folder / "rollout.json").read_bytes()
    for given in (folder, folder.parent):
        assert cli.cmd_regrade(Namespace(run_folder=given, compare=True, changed_since=None))
        assert "exactly what the record says" in capsys.readouterr().out
    assert (folder / "rollout.json").read_bytes() == before


def test_a_forged_verdict_is_found(repo, grader, monkeypatch, tmp_path, capsys):
    record, folder = attempt(monkeypatch, tmp_path, repo.task, 1)
    forged = Verdict(passed=True, reward=1.0, summary="3 moves")
    write_json(folder / "rollout.json", dataclasses.replace(record, verdict=forged))
    assert not cli.cmd_regrade(Namespace(run_folder=folder, compare=True, changed_since=None))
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
    (repo.rollout / SUBMISSION).unlink()
    with pytest.raises(UsageError, match="cannot be graded again"):
        runner.differences(repo.rollout)
    _, folder = attempt(monkeypatch, tmp_path, repo.task, 3)
    (repo.task.directory / "instruction.md").write_text("Changed.", "utf-8")
    with pytest.raises(UsageError, match="has changed since"):
        runner.differences(folder)
    with pytest.raises(UsageError, match=r"no rollout\.json"):
        cli.cmd_regrade(Namespace(run_folder=tmp_path, compare=True, changed_since=None))


def test_a_huge_submission_is_left_out_and_the_person_is_told(repo, grader, monkeypatch, tmp_path):
    monkeypatch.setattr(submissions, "MAX_BYTES", 8)
    record, folder = attempt(monkeypatch, tmp_path, repo.task, 3)
    assert not (folder / SUBMISSION).exists()
    assert "1 files and folders, 15 bytes" in (folder / TOO_LARGE).read_text("utf-8")
    assert all(
        check.passed
        for check in check_rollout(
            posted_as(repo.task, record, folder), dataclasses.replace(repo.task, kind="workspace")
        )
    )
    assert load_record(folder) == record
    assert "nobody else can grade it again" in runner.finish_rollout(repo.task, record, folder, post=False)


def test_a_submission_survives_with_its_own_git_files(tmp_path):
    """A folder would not: Git would obey the first two, and post nothing at all because of the third."""
    folder = tmp_path / "submission"
    files = {
        ".gitattributes": b"* text eol=lf\n",
        ".gitignore": b"*\n",
        ".git/HEAD": b"ref: refs/heads/main\n",
        "game/crlf.txt": b"a\r\nb\r\n",
        "game/ünï.bin": bytes(range(256)),
    }
    for name, data in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
    (folder / "empty").mkdir()
    assert pack(folder, tmp_path / SUBMISSION)
    unpack(tmp_path / SUBMISSION, tmp_path / "back")
    back = {p.relative_to(tmp_path / "back").as_posix(): p for p in (tmp_path / "back").rglob("*")}
    assert {name: p.read_bytes() for name, p in back.items() if p.is_file()} == files
    assert back["empty"].is_dir()
    os.utime(folder / "game" / "crlf.txt", (1, 1))
    assert pack(folder, tmp_path / "second.tar")
    assert (tmp_path / "second.tar").read_bytes() == (tmp_path / SUBMISSION).read_bytes()


def hostile(name, **fields):
    entry = tarfile.TarInfo(name)
    for field, value in fields.items():
        setattr(entry, field, value)
    return entry


def test_a_submission_made_to_do_harm_stays_in_its_folder(tmp_path):
    (tmp_path / "secret").write_text("ours", "utf-8")
    with tarfile.open(tmp_path / "links.tar", "w") as tar:
        tar.addfile(hostile("answer", type=tarfile.SYMTYPE, linkname="../secret"))
        tar.addfile(hostile("hard", type=tarfile.LNKTYPE, linkname="../secret"))
        tar.addfile(hostile("pipe", type=tarfile.FIFOTYPE))
    unpack(tmp_path / "links.tar", tmp_path / "a")
    assert list((tmp_path / "a").iterdir()) == []
    with tarfile.open(tmp_path / "climbs.tar", "w") as tar:
        tar.addfile(hostile("../secret", size=6), io.BytesIO(b"theirs"))
    with pytest.raises(UsageError, match="cannot be unpacked"):
        unpack(tmp_path / "climbs.tar", tmp_path / "b")
    assert (tmp_path / "secret").read_text("utf-8") == "ours"
    # A few bytes that claim to be a very large file.
    (tmp_path / "bomb.tar").write_bytes(hostile("big", size=10**12).tobuf() + bytes(1024))
    with pytest.raises(UsageError, match="more than"):
        unpack(tmp_path / "bomb.tar", tmp_path / "c")
    (tmp_path / "not.tar").write_bytes(b"hello")
    with pytest.raises(UsageError, match="cannot be unpacked"):
        unpack(tmp_path / "not.tar", tmp_path / "d")


# Joined at run time so that secret scanners do not trip over this file.
ADDRESS, HOME = "someone" + "@mail.test", "/home/" + "someone/project"


@pytest.mark.parametrize(
    ("name", "data", "kinds"),
    [
        ("a.txt", f"by {ADDRESS}".encode(), ["submission.tar/a.txt:1 email address"]),
        ("a.out", b"\x7fELF\0" + HOME.encode() + b"\0" + bytes(9), ["submission.tar/a.out home path"]),
        ("a.out", b"\x7fELF\0" + ADDRESS.encode() + b"\0", ["submission.tar/a.out email address"]),
        ("a.txt", ADDRESS.encode("utf-16"), ["submission.tar/a.txt email address"]),
        (f"{ADDRESS}.txt", b"hello", ["the name of a file: email address"]),
        ("config", b"url = git@github.com:someone/game", []),
        ("noise.png", b"\0\xffa@b.cd\0", []),
    ],
)
def test_private_data_is_found_inside_a_submission(tmp_path, name, data, kinds):
    folder, rollout = tmp_path / "submission", tmp_path / "rollout"
    folder.mkdir()
    rollout.mkdir()
    (folder / name).write_bytes(data)
    assert pack(folder, rollout / SUBMISSION)
    assert scan_private(rollout) == kinds


@pytest.mark.parametrize(("kind", "doubt"), [("session", False), ("workspace", True)])
def test_a_difference_is_not_an_accusation_if_a_program_was_run(
    repo, grader, monkeypatch, capsys, kind, doubt
):
    monkeypatch.setattr(cli, "differences", lambda folder: ["reward is 0.4, but the record says 0.5"])
    monkeypatch.setattr(cli, "find_task", lambda name: dataclasses.replace(repo.task, kind=kind))
    assert not cli.cmd_regrade(Namespace(run_folder=repo.rollout, compare=True, changed_since=None))
    assert ("does not have to mean" in capsys.readouterr().out) is doubt


def test_validate_names_a_submission_that_cannot_be_read(repo):
    (repo.rollout / SUBMISSION).write_bytes(b"hello")
    [failed] = [c for c in check_rollout(repo.rollout, repo.task) if not c.passed]
    assert "submission.tar cannot be searched" in failed.detail


@pytest.fixture
def packed(repo, tmp_path):
    """A posted attempt with a small submission."""
    folder = tmp_path / "handed in"
    (folder / "game").mkdir(parents=True)
    (folder / "game" / "moves.txt").write_bytes(b"add\n")
    assert pack(folder, repo.rollout / SUBMISSION)
    return repo.rollout / SUBMISSION


def problems(repo):
    return [c.detail for c in check_rollout(repo.rollout, repo.task) if not c.passed]


def test_nothing_can_hide_between_the_files_of_a_submission(repo, packed):
    good = packed.read_bytes()
    assert problems(repo) == []
    pax = io.BytesIO()
    with tarfile.open(fileobj=pax, mode="w", format=tarfile.PAX_FORMAT, pax_headers={"comment": HOME}) as tar:
        tar.addfile(hostile("moves.txt"))
    owner = io.BytesIO()
    with tarfile.open(fileobj=owner, mode="w") as tar:
        tar.addfile(hostile("moves.txt", uname=HOME))
    for data in (good + HOME.encode(), good + bytes(512) + HOME.encode(), pax.getvalue(), owner.getvalue()):
        packed.write_bytes(data)
        [detail] = problems(repo)
        assert "is not as `run` made it" in detail


def test_the_same_files_give_the_same_bytes_with_every_version_of_python(packed):
    """If this fails, `validate` would refuse submissions that were packed before."""
    assert (
        hashlib.sha256(packed.read_bytes()).hexdigest()
        == "9910aa6972d552976577a0599f52c1fc65926554085718422aa567e759e85e36"
    )


@pytest.mark.parametrize("names", [("a", "a/b"), ("a/b", "a"), ("x" * 300,), ("a\0b",)])
def test_an_archive_that_does_not_fit_is_an_ordinary_error(repo, tmp_path, names):
    with tarfile.open(repo.rollout / SUBMISSION, "w", format=tarfile.PAX_FORMAT) as tar:
        for name in names:
            tar.addfile(hostile(name))
    problems(repo)  # One bad archive must not stop `validate`.
    with contextlib.suppress(UsageError):
        unpack(repo.rollout / SUBMISSION, tmp_path / "out")


def test_a_leak_in_a_name_that_is_no_text_can_be_printed(repo, tmp_path):
    folder = tmp_path / "handed in"
    folder.mkdir()
    try:
        (folder / "bad\udcff.txt").write_text(ADDRESS, "utf-8")
    except OSError:
        pytest.skip("this system takes only names that are text")
    assert pack(folder, repo.rollout / SUBMISSION)
    [detail] = problems(repo)
    assert "email address" in detail
    detail.encode("utf-8")


def test_a_file_that_nobody_may_read_is_handed_in_all_the_same(tmp_path):
    folder = tmp_path / "submission"
    folder.mkdir()
    (folder / "closed").write_text("mine", "utf-8")
    (folder / "closed").chmod(0)
    assert keep_plain_files(folder)
    assert (folder / "closed").stat().st_mode & 0o600 == 0o600
    assert pack(folder, tmp_path / SUBMISSION)


def test_hard_links_programs_and_empty_files_survive(tmp_path):
    folder = tmp_path / "submission"
    folder.mkdir()
    (folder / "one").write_bytes(b"same")
    os.link(folder / "one", folder / "two")
    (folder / "empty").touch()
    (folder / "run.sh").write_bytes(b"#!/bin/sh\n")
    (folder / "run.sh").chmod(0o755)
    assert pack(folder, tmp_path / SUBMISSION)
    assert is_as_packed(tmp_path / SUBMISSION)
    unpack(tmp_path / SUBMISSION, tmp_path / "back")
    assert {p.name: p.read_bytes() for p in (tmp_path / "back").iterdir()} == {
        "one": b"same", "two": b"same", "empty": b"", "run.sh": b"#!/bin/sh\n",
    }  # fmt: skip
    assert (tmp_path / "back" / "run.sh").stat().st_mode == (folder / "run.sh").stat().st_mode


@pytest.fixture
def posted(repo, grader, monkeypatch, tmp_path):
    """An attempt in the repository, and what git would call its files."""
    folder = posted_as(repo.task, *attempt(monkeypatch, tmp_path, repo.task, 3))
    names = [f.relative_to(tasks.ENVIRONMENTS.parent).as_posix() for f in folder.iterdir()]
    monkeypatch.setattr(cli, "changed_files", lambda since: names)
    return folder


def grade_changed(**other):
    return cli.cmd_regrade(
        Namespace(**{"run_folder": None, "compare": True, "changed_since": "main"} | other)
    )


def test_a_pull_request_with_an_honest_attempt_passes(posted, capsys):
    assert grade_changed()
    said = capsys.readouterr().out
    assert "1 posted attempts changed, and 1 of them" in said and f"ok   {posted.parent.name}/" in said


def test_a_pull_request_with_a_forged_attempt_fails(posted, monkeypatch, capsys):
    record = load_record(posted)
    write_json(
        posted / "rollout.json",
        dataclasses.replace(record, verdict=Verdict(passed=True, reward=1.0, summary="9 moves")),
    )
    assert not grade_changed()
    assert "summary is '3 moves', but the record says '9 moves'" in capsys.readouterr().out
    # The grader of such a task runs the agent's program, which can do better one time than another.
    find = cli.find_task
    monkeypatch.setattr(cli, "find_task", lambda name: dataclasses.replace(find(name), kind="workspace"))
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert grade_changed()
    said = capsys.readouterr().out
    assert "look " in said and "::warning::" not in said
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(cli, "differences", lambda folder: ["100%\n::error::no"])
    assert grade_changed()
    assert "record: 100%25%0A::error::no\n" in capsys.readouterr().out, "text may not give GitHub orders"


def test_an_attempt_without_what_was_handed_in_needs_no_docker(posted, monkeypatch, capsys):
    (posted / SUBMISSION).unlink()
    monkeypatch.setattr(cli.doctor, "require", lambda what: pytest.fail("asked for Docker"))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert grade_changed()
    said = capsys.readouterr().out
    assert "1 posted attempts changed, and 0 of them" in said
    assert "::warning::nobody/" in said and "cannot be graded again" in said
    shutil.rmtree(posted)
    assert grade_changed()
    assert "0 posted attempts changed" in capsys.readouterr().out


def test_changed_since_goes_only_with_compare(posted):
    for wrong in ({"compare": False}, {"run_folder": posted}, {"changed_since": None}):
        with pytest.raises(UsageError):
            grade_changed(**wrong)


def test_a_posted_attempt_gets_the_job_that_grades_it(posted):
    file = (posted / "rollout.json").relative_to(tasks.ENVIRONMENTS.parent).as_posix()
    assert make_plan([file]).tasks
    (posted / SUBMISSION).unlink()
    assert make_plan([file]).tasks, "it says that nobody can grade this one"
    shutil.rmtree(posted)
    assert not make_plan([file]).tasks


def test_forged_checks_and_metrics_are_found():
    honest = Verdict(True, 1.0, "won", (Check("reached the end", True),), {"moves": 9})
    assert runner._verdict_differences(honest, honest) == []
    forged = dataclasses.replace(honest, metrics={"moves": 3, "optimal": 3})
    assert runner._verdict_differences(honest, forged) == [
        "metric moves is 9, but the record says 3",
        "metric optimal is None, but the record says 3",
    ]
    forged = dataclasses.replace(honest, checks=(*honest.checks, Check("used no hint", True)))
    [found] = runner._verdict_differences(honest, forged)
    assert found.endswith("not those in the record: used no hint")


def failed_checks(folder, task):
    return [check.name for check in check_rollout(folder, task) if not check.passed]


def test_what_was_handed_in_cannot_be_left_out_in_silence(posted, repo):
    makes_files = dataclasses.replace(repo.task, kind="workspace")
    missing = ["what the agent handed in is here"]
    assert failed_checks(posted, repo.task) == []
    (posted / SUBMISSION).unlink()
    assert failed_checks(posted, repo.task) == failed_checks(posted, makes_files) == missing
    (posted / TOO_LARGE).write_text("too big, sorry", "utf-8")
    assert failed_checks(posted, repo.task) == missing, "a log of moves is never that large"
    assert failed_checks(posted, makes_files) == []


def test_a_first_attempt_can_be_neither_edited_nor_copied(posted, repo, monkeypatch, tmp_path):
    (posted / SUBMISSION).unlink()
    name = posted.relative_to(tasks.ENVIRONMENTS.parent).as_posix()
    listed = tmp_path / "first.txt"
    listed.write_text(f"{tasks.folder_hash(posted)} {name}\n", "utf-8")
    monkeypatch.setattr(rollouts, "FIRST_ATTEMPTS", listed)
    assert failed_checks(posted, repo.task) == []
    copy = shutil.copytree(posted, posted.parents[1] / "super-model" / posted.name)
    write_json(copy / "rollout.json", dataclasses.replace(load_record(posted), model="super-model"))
    assert "what the agent handed in is here" in failed_checks(copy, repo.task)
    changed = Verdict(passed=True, reward=1.0, summary="everything is exact")
    write_json(posted / "rollout.json", dataclasses.replace(load_record(posted), verdict=changed))
    assert failed_checks(posted, repo.task) == ["the attempt is as it was posted"]
    (posted / TOO_LARGE).write_text("too big, sorry", "utf-8")
    assert "the attempt is as it was posted" in failed_checks(posted, repo.task)


def test_the_list_of_first_attempts_is_closed():
    lines = [line.split() for line in rollouts.FIRST_ATTEMPTS.read_text("utf-8").splitlines()]
    assert len({path for _, path in lines}) == len(lines) == 26
    for digest, path in lines:
        assert path.rpartition("/")[2] < "20261223T17", "attempts have kept what was handed in since then"
        assert tasks.folder_hash(tasks.REPO / path) == digest


@pytest.mark.parametrize("where", ["run", "model", "rollouts", "task", "file"])
def test_an_attempt_behind_a_link_is_refused(posted, repo, tmp_path, where):
    """Git would name only the link, and nothing would grade the attempt."""
    real = {
        "run": posted,
        "model": posted.parent,
        "rollouts": repo.task.rollouts,
        "task": repo.task.path,
        "file": posted / "rollout.json",
    }[where]
    hidden = tmp_path / "hidden"
    real.rename(hidden)
    try:
        real.symlink_to(hidden, target_is_directory=hidden.is_dir())
    except OSError:
        pytest.skip("this system lets only administrators make links")
    failed = [check for _, checks in rollouts.validate() for check in checks if not check.passed]
    assert "there are no links" in [check.name for check in failed]


def test_a_linked_game_that_moved_has_all_its_attempts_graded(posted, repo):
    link = repo.environment.parent.relative_to(tasks.ENVIRONMENTS.parent).as_posix()
    assert posted in changed_attempts([link]) and repo.rollout in changed_attempts([link])
    assert changed_attempts([f"{link}/gone", "docs"]) == []
    plan = make_plan([link])
    assert plan.tasks and link in plan.tests
