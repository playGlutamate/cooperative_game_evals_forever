"""What a task's containers are: their limits, their images, and the live game in terms of tool calls.

Everything that talks to Docker is in `playtester.containers`, the engine that playtests use too. The numbers
here are a part of every posted result: change one, and new attempts cannot be compared with old ones.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from types import TracebackType
from typing import Self

from core.errors import InfraError
from core.tasks import REPO, Task
from interfaces import ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject
from playtester.containers.engine import Engine, Output
from playtester.containers.files import TooMuchError
from playtester.containers.lines import LineSession, container_session
from playtester.containers.workspace import ContainerShell, judge

LIMITS = ("--network", "none", "--memory", "768m", "--cpus", "1", "--pids-limit", "256", "--label", "cge=1")
DOCKER = Engine("docker")
_being_graded: set[Path] = set()
MAX_DEPTH = 64
MAX_COPY_BYTES = 256 * 1024 * 1024
# Whether a submission can be collected. It is asked in the container, as for every posted attempt, because
# what `du` counts depends on the image. An agent can put a `du` of its own there, so the engine looks once
# more while it copies, and takes no more than this either way.
CAN_BE_COPIED = """
test -f "$1" || test -d "$1" || exit 1
test -z "$(find "$1/" -mindepth "$2" -print -quit 2>/dev/null)" || exit 1
test "$(du -sb "$1" | cut -f1)" -le "$3"
"""


def docker(*args: str, timeout: float = 120) -> Output:
    return DOCKER.run(*args, timeout=timeout)


def build(task: Task, role: str) -> str:
    """Build `task/<role>/Dockerfile` with the repository root as context."""
    tag = f"cge/{task.id}:{role}".lower()
    dockerfile = task.directory / role / "Dockerfile"
    docker("build", "-q", "-t", tag, "-f", str(dockerfile), str(REPO), timeout=900)
    return tag


class Session:
    """A live game in its own container. Agents reach it only through tool calls."""

    def __init__(self, image: str, lines: LineSession | None = None) -> None:
        self._lines = lines or container_session(DOCKER, image, LIMITS, "cge-session")

    async def __aenter__(self) -> Self:
        await self._lines.__aenter__()
        return self

    async def __aexit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        await self._lines.__aexit__(kind, error, trace)

    async def tools(self) -> list[ToolSpec]:
        return [ToolSpec.from_json(t) for t in (await self._lines.request({"op": "describe"}))["tools"]]

    async def call(self, call: ToolCall) -> ToolResult:
        return ToolResult.from_json(await self._lines.request({"op": "call", **call.to_json()}))

    async def leave(self, player: int) -> None:
        await self._lines.request({"op": "leave", "player": player})

    async def export(self) -> JsonObject:
        """The trusted record of play, written by the session itself."""
        return await self._lines.request({"op": "export"})


class Workspace(ContainerShell):
    """A container with a shell for the agent, who is root in it, as in every posted attempt."""

    def __init__(self, image: str, workdir: str) -> None:
        super().__init__(DOCKER, f"cge-workspace-{uuid.uuid4().hex[:10]}", workdir, owner=0)
        self._image = image

    def __enter__(self) -> Self:
        docker("run", "-d", "--rm", "--init", "--name", self._name, *LIMITS, "-w", self.folder,
               self._image, "sleep", "infinity")  # fmt: skip
        return self

    # No rule of a task, only a guard for our disk: a build or its packages may well be left in a submission.
    most_files = 1_000_000

    def copy_out(self, source: str, target: Path, most_bytes: int = MAX_COPY_BYTES) -> bool:
        """False when the agent never made the file, or made something that cannot be collected."""
        limits = [str(MAX_DEPTH), str(most_bytes)]
        found = self._exec(["sh", "-c", CAN_BE_COPIED, "copy", source, *limits], 30)
        if found is None or found.returncode != 0:
            return False
        try:
            return super().copy_out(source, target, most_bytes)
        except TooMuchError:
            return False


def verify(image: str, submission: Path, output: Path, timeout: float) -> None:
    """Grade in a fresh container. The verifier must write `/verdict/verdict.json`."""
    _being_graded.add(submission)
    try:
        judge(DOCKER, image, LIMITS, submission, output, seconds=timeout, prefix="cge-verifier")
    finally:
        _being_graded.discard(submission)


def end_gradings() -> None:
    """Ends the graders that this program has started, known by the submission that they have open."""
    for submission in tuple(_being_graded):
        for name in docker("ps", "-q", "--filter", f"volume={submission}").stdout.decode().split():
            DOCKER.remove(name, "-v")


__all__ = ["LIMITS", "InfraError", "Session", "Workspace", "build", "docker", "verify"]
