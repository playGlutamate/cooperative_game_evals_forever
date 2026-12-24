"""What a hanging container and a broken Docker mean for a task: the agent's doing, and nobody's.

The parts themselves are tested in tests/playtester/test_container_parts.py.
"""

import pytest

from core.containers import InfraError, Workspace
from core.runner import workspace_tool
from playtester.containers import ContainerError, workspace
from playtester.containers.engine import Engine, Output
from playtester.containers.workspace import TIMED_OUT


def container(monkeypatch, *, docker_works):
    """A workspace where every command hangs."""

    def hangs(*arguments):
        raise TimeoutError("docker exec did not return")

    def docker(engine, *arguments, **options):
        if arguments[0] == "version" and docker_works:
            return Output(0, b"29\n")
        raise ContainerError(f"docker {arguments[0]} failed")

    monkeypatch.setattr(workspace, "run_bounded", hangs)
    monkeypatch.setattr(Engine, "run", docker)
    return Workspace("unused", "/workspace")


def test_a_command_that_hangs_is_the_agents_problem(monkeypatch, tmp_path):
    space = container(monkeypatch, docker_works=True)
    assert space.bash("hang")[0] == TIMED_OUT
    assert workspace_tool(space, "view_image", {"path": "/workspace/pipe"}).is_error
    assert not space.copy_out("/workspace/pipe", tmp_path / "pipe")


def test_docker_that_does_not_answer_is_the_harness_problem(monkeypatch, tmp_path):
    space = container(monkeypatch, docker_works=False)
    for call in (
        lambda: space.bash("hang"),
        lambda: workspace_tool(space, "view_image", {"path": "/workspace/a.png"}),
        lambda: space.copy_out("/workspace/a.png", tmp_path / "a.png"),
    ):
        with pytest.raises(InfraError, match="docker version failed"):
            call()
