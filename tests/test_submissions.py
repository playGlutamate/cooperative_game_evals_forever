import os
import subprocess
import sys
import time

import pytest

from core import containers
from core.containers import (
    OUTPUT_LIMIT,
    TIMED_OUT,
    InfraError,
    Output,
    Workspace,
    keep_plain_files,
    run_bounded,
)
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


def container(monkeypatch, *, docker_works):
    """A workspace where every command hangs."""

    def docker_exec(*arguments):
        raise InfraError("docker exec did not return")

    def docker(*arguments, **options):
        if arguments[0] == "version" and docker_works:
            return subprocess.CompletedProcess(arguments, 0, b"29\n", b"")
        raise InfraError(f"docker {arguments[0]} failed")

    monkeypatch.setattr(containers, "docker_exec", docker_exec)
    monkeypatch.setattr(containers, "docker", docker)
    return Workspace("unused", "/workspace")


def test_a_command_that_hangs_is_the_agents_problem(monkeypatch, tmp_path):
    workspace = container(monkeypatch, docker_works=True)
    assert workspace.bash("hang")[0] == TIMED_OUT
    assert workspace_tool(workspace, "view_image", {"path": "/workspace/pipe"}).is_error
    assert not workspace.copy_out("/workspace/pipe", tmp_path / "pipe")


def test_docker_that_does_not_answer_is_the_harness_problem(monkeypatch, tmp_path):
    workspace = container(monkeypatch, docker_works=False)
    for call in (
        lambda: workspace.bash("hang"),
        lambda: workspace_tool(workspace, "view_image", {"path": "/workspace/a.png"}),
        lambda: workspace.copy_out("/workspace/a.png", tmp_path / "a.png"),
    ):
        with pytest.raises(InfraError, match="docker version failed"):
            call()


def test_a_copy_that_fails_leaves_nothing_behind(monkeypatch, tmp_path):
    target = tmp_path / "answer"

    def docker(*arguments, **options):
        if arguments[0] == "version":
            return subprocess.CompletedProcess(arguments, 0, b"29\n", b"")
        if arguments[0] == "cp":
            target.mkdir()
            (target / "half").write_text("half", encoding="utf-8")
        raise InfraError("No such container")  # The agent stopped it after the check, during the copy.

    monkeypatch.setattr(containers, "docker", docker)
    monkeypatch.setattr(containers, "docker_exec", lambda *arguments: Output(0))
    assert not Workspace("unused", "/workspace").copy_out("/workspace/answer", target)
    assert not target.exists()


def python(code):
    return [sys.executable, "-c", code]


def test_ordinary_output_is_kept_whole():
    code = "import sys; sys.stdout.buffer.write(b'out'); sys.stderr.buffer.write(b'err'); sys.exit(3)"
    assert run_bounded(python(code), 20, 100) == Output(3, b"out", b"err", 0)


def test_a_flood_keeps_only_its_two_ends():
    code = "import sys; w = sys.stdout.write; w('start'); [w('x' * 1000) for _ in range(5000)]; w('the end')"
    done = run_bounded(python(code), 20, 1000)
    assert len(done.stdout) == 2000
    assert done.stdout.startswith(b"startx")
    assert done.stdout.endswith(b"xthe end")
    assert done.dropped == 5 + 5_000_000 + 7 - 2000


def test_a_program_that_never_ends_is_stopped():
    started = time.monotonic()
    with pytest.raises(InfraError):
        run_bounded(python("while True: print('x' * 1000)"), 1, 1000)
    assert time.monotonic() - started < 10


def test_a_child_that_keeps_the_output_open_does_not_outlast_the_limit():
    started = time.monotonic()
    with pytest.raises(InfraError):
        run_bounded(["sh", "-c", "sleep 8 & echo hi"], 0.5, 1000)
    assert time.monotonic() - started < 5


def test_the_agent_is_told_how_much_was_cut(monkeypatch):
    done = Output(0, b"a" * 20_000, b"z" * 20_000, dropped=1_000_000)
    monkeypatch.setattr(containers, "docker_exec", lambda *arguments: done)
    _, text = Workspace("unused", "/workspace").bash("noise")
    assert text.startswith("aaa") and text.endswith("zzz")
    assert f"[{1_040_000 - OUTPUT_LIMIT} characters cut]" in text
