"""A pull request may skip a task's check only if it cannot change what that check does."""

import subprocess
import sys
from argparse import Namespace

import pytest

from core import cli, tasks
from core.affected import SHOWING, affected, changed_files
from core.errors import UsageError
from core.seal import sources
from interfaces import Verdict

GAME = "playtest_environments/so/someone/counter"


@pytest.fixture
def game(repo):
    """`count_up` copies the rules and all level files, `count_together` copies nothing."""
    verifier = repo.task.directory / "verifier"
    verifier.mkdir()
    (verifier / "Dockerfile").write_text(
        f"FROM x\nCOPY interfaces/ /app/\nCOPY {GAME}/environment/rules {GAME}/environment/lev*.txt /app/\n",
        "utf-8",
    )
    return tasks.all_tasks()


def names(changed, among):
    return [task.path.name for task in affected(changed, among)[0]]


@pytest.mark.parametrize(
    ("file", "expected"),
    [
        (f"{GAME}/derived_tasks/count_up/task/instruction.md", ["count_up"]),
        (f"{GAME}/derived_tasks/count_together/task/task.toml", ["count_together"]),
        (f"{GAME}/environment/rules/engine.py", ["count_up"]),
        (f"{GAME}/environment/rules/deep/er.py", ["count_up"]),
        (f"{GAME}/environment/level_2.txt", ["count_up"]),
        # What git reports for a submodule that moved, or a folder that became a link.
        (GAME, ["count_together", "count_up"]),
        (f"{GAME}/environment", ["count_up"]),
        (f"{GAME}/environment/rules", ["count_up"]),
        # A name that only begins the same.
        (f"{GAME}/environment/rules_of_golf.md", []),
        (f"{GAME}/environment/web/game.js", []),
        (f"{GAME}/derived_tasks/count_up/README.md", []),
        (f"{GAME}/derived_tasks/count_up/rollouts/a/b/rollout.json", []),
        ("README.md", []),
        ("docs/media/a.gif", []),
        ("tests/test_affected.py", []),
        ("core/gallery.py", []),
        ("core/replay_viewer/viewer.html", []),
        # These run or build every check. So does whatever this program has never heard of.
        ("core/gallery_of_rogues.py", ["count_together", "count_up"]),
        ("core/runner.py", ["count_together", "count_up"]),
        ("interfaces/rollout.py", ["count_together", "count_up"]),
        (".github/workflows/ci.yml", ["count_together", "count_up"]),
        (".dockerignore", ["count_together", "count_up"]),
        ("uv.lock", ["count_together", "count_up"]),
        ("something/new.txt", ["count_together", "count_up"]),
    ],
)
def test_a_change_selects_the_tasks_that_it_reaches(game, file, expected):
    assert names([file], game) == expected
    assert names(["README.md", file], game) == expected


def test_no_change_at_all_is_suspicious_and_checks_everything(game):
    assert len(names([], game)) == 2


def test_every_file_that_a_real_task_uses_selects_it():
    root = tasks.ENVIRONMENTS.parent
    found = tasks.all_tasks()
    for task in found:
        used = {p for p in task.directory.rglob("*") if p.is_file()}
        for dockerfile in task.directory.rglob("Dockerfile"):
            for source in sources(dockerfile):
                for path in root.glob(source.strip("/")):
                    used |= {p for p in path.rglob("*") if p.is_file()} if path.is_dir() else {path}
        # One by one, because a single file may be all that changed.
        missed = [p for p in used if not affected([p.relative_to(root).as_posix()], [task])[0]]
        assert not missed, task.id


def test_what_only_shows_things_takes_no_part_in_a_check():
    code = "import sys, core.affected, core.doctor, core.runner; print(*sys.modules)"
    done = subprocess.run(
        [sys.executable, "-c", code], cwd=tasks.REPO, capture_output=True, text=True, check=True
    )
    used = set(done.stdout.split())
    assert {"core.runner", "core.containers", "core.tasks"} <= used
    assert not used & {f"core.{name}" for name in SHOWING}
    for name in SHOWING:
        assert list((tasks.REPO / "core").glob(f"{name}*")), f"{name} is gone, so take it out of the list"


def git(folder, *arguments):
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false")
    subprocess.run(["git", *identity, *arguments], cwd=folder, check=True, capture_output=True)


def test_changed_files_include_moves_deletions_and_uncommitted_work(tmp_path, monkeypatch):
    monkeypatch.setattr(tasks, "REPO", tmp_path)
    git(tmp_path, "init", "-b", "main")
    for name in ("same", "edited", "deleted", "old name"):
        (tmp_path / name).write_text(name * 20, "utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "first")
    git(tmp_path, "checkout", "-b", "work")
    git(tmp_path, "mv", "old name", "nëw name")
    git(tmp_path, "rm", "deleted")
    git(tmp_path, "commit", "-m", "second")
    (tmp_path / "edited").write_text("x", "utf-8")
    (tmp_path / "untracked").write_text("x", "utf-8")
    git(tmp_path, "checkout", "main")
    git(tmp_path, "stash", "-u")
    (tmp_path / "later on main").write_text("x", "utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "third")
    git(tmp_path, "checkout", "work")
    git(tmp_path, "stash", "pop")
    assert changed_files("main") == ["deleted", "edited", "nëw name", "old name", "untracked"]
    with pytest.raises(UsageError, match="git merge-base failed"):
        changed_files("no-such-branch")


def test_the_command_checks_only_those_tasks(game, monkeypatch, capsys):
    seen = []
    passed, failed = (Verdict(passed=p, reward=float(p), summary="") for p in (True, False))
    monkeypatch.setattr(cli.doctor, "require", lambda what: None)
    monkeypatch.setattr(cli, "check", lambda task: seen.append(task.path.name) or (passed, failed))
    arguments = Namespace(task="all", parallel=1, without=[], changed_since="main")
    monkeypatch.setattr(cli, "changed_files", lambda since: [f"{GAME}/environment/level_1.txt"])
    assert cli.cmd_check(arguments)
    assert seen == ["count_up"]
    monkeypatch.setattr(cli, "changed_files", lambda since: ["README.md"])
    assert cli.cmd_check(arguments)
    assert seen == ["count_up"]
