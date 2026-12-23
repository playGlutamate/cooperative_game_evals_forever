import os
import subprocess

import pytest

from core import containers
from core.containers import TIMED_OUT, InfraError, Workspace, keep_plain_files
from core.runner import workspace_tool


def test_only_plain_files_and_folders_are_left(tmp_path):
    secret = tmp_path / "reference.txt"
    secret.write_text("the answer", encoding="utf-8")
    root = tmp_path / "submission"
    closed = root / "src" / "closed"
    closed.mkdir(parents=True)
    (root / "kept.txt").write_text("mine", encoding="utf-8")
    (root / "answer.txt").symlink_to(secret)
    (root / "folder").symlink_to(tmp_path)
    (closed / "answer.txt").symlink_to(secret)
    if hasattr(os, "mkfifo"):  # Windows has no such pipes
        os.mkfifo(root / "pipe")
    closed.chmod(0)
    assert keep_plain_files(root)
    left = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    assert left == ["kept.txt", "src", "src/closed"]
    assert secret.read_text(encoding="utf-8") == "the answer"


def test_a_link_in_place_of_the_file_counts_as_missing(tmp_path):
    link = tmp_path / "answer.txt"
    link.symlink_to("/app/reference.txt")
    assert not keep_plain_files(link)
    assert not link.is_symlink()


def test_very_deep_folders_do_not_stop_the_cleaning(tmp_path):
    root = tmp_path / "submission"
    here = root
    here.mkdir()
    # Deeper than Python can recurse, unless the system does not allow such a long path, as macOS.
    longest = os.pathconf("/", "PC_PATH_MAX") if hasattr(os, "pathconf") else 32_000
    for _ in range(min(1200, (longest - len(str(root)) - len("/link/")) // 2)):
        here = here / "a"
        here.mkdir()
    (here / "link").symlink_to("/etc/passwd")
    try:
        assert keep_plain_files(root)
        assert not (here / "link").is_symlink()
    finally:
        subprocess.run(["rm", "-rf", root], check=True)


def container(monkeypatch, *, answers):
    """A workspace where every command hangs. `answers` says whether the container itself still works."""

    def docker_exec(name, command, timeout):
        if list(command) == ["true"]:
            return subprocess.CompletedProcess(command, 0 if answers else 1, b"", b"")
        raise InfraError("docker exec did not return")

    monkeypatch.setattr(containers, "docker_exec", docker_exec)
    return Workspace("unused", "/workspace")


def test_a_command_that_hangs_is_the_agents_problem(monkeypatch, tmp_path):
    workspace = container(monkeypatch, answers=True)
    assert workspace.bash("hang")[0] == TIMED_OUT
    assert workspace_tool(workspace, "view_image", {"path": "/workspace/pipe"}).is_error
    assert not workspace.copy_out("/workspace/pipe", tmp_path / "pipe")


def test_a_container_that_is_gone_is_the_harness_problem(monkeypatch, tmp_path):
    workspace = container(monkeypatch, answers=False)
    for call in (
        lambda: workspace.bash("hang"),
        lambda: workspace_tool(workspace, "view_image", {"path": "/workspace/a.png"}),
        lambda: workspace.copy_out("/workspace/a.png", tmp_path / "a.png"),
    ):
        with pytest.raises(InfraError, match="no longer answers"):
            call()


def test_a_copy_that_fails_leaves_nothing_behind(monkeypatch, tmp_path):
    target = tmp_path / "answer"

    def docker(*arguments):
        target.mkdir()
        (target / "half").write_text("half", encoding="utf-8")
        raise InfraError("docker cp failed")

    monkeypatch.setattr(containers, "docker", docker)
    done = subprocess.CompletedProcess([], 0, b"", b"")
    monkeypatch.setattr(containers, "docker_exec", lambda *arguments: done)
    assert not Workspace("unused", "/workspace").copy_out("/workspace/answer", target)
    assert not target.exists()
