"""Docker, with the network off. Every container is labelled, capped and removed after use."""

from __future__ import annotations

import asyncio
import json
import subprocess
import uuid
from collections.abc import Sequence
from pathlib import Path
from types import TracebackType
from typing import Self

from core.tasks import REPO, Task
from interfaces import ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject, canonical_json

LIMITS = ("--network", "none", "--memory", "768m", "--cpus", "1", "--pids-limit", "256", "--label", "cge=1")
MAX_LINE = 32 * 1024 * 1024
OUTPUT_LIMIT = 16_000


class InfraError(RuntimeError):
    """The harness failed, not the agent. Such runs are never scored."""


def docker(*args: str, timeout: float = 120) -> subprocess.CompletedProcess[bytes]:
    try:
        done = subprocess.run(["docker", *args], capture_output=True, timeout=timeout)
    except (subprocess.TimeoutExpired, FileNotFoundError) as error:
        raise InfraError(f"docker {args[0]}: {error}") from error
    if done.returncode != 0:
        raise InfraError(f"docker {args[0]} failed: {done.stderr.decode(errors='replace')[-2000:]}")
    return done


def build(task: Task, role: str) -> str:
    """Build `task/<role>/Dockerfile` with the repository root as context."""
    tag = f"cge/{task.id}:{role}".lower()
    dockerfile = task.directory / role / "Dockerfile"
    docker("build", "-q", "-t", tag, "-f", str(dockerfile), str(REPO), timeout=900)
    return tag


class Session:
    """A live game in its own container. Agents reach it only through tool calls."""

    def __init__(self, image: str) -> None:
        self._name = f"cge-session-{uuid.uuid4().hex[:10]}"
        self._image = image
        self._process: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> Self:
        self._process = await asyncio.create_subprocess_exec(
            "docker", "run", "-i", "--rm", "--read-only", "--name", self._name, *LIMITS, self._image,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            limit=MAX_LINE,
        )  # fmt: skip
        return self

    async def __aexit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        await asyncio.to_thread(subprocess.run, ["docker", "rm", "-f", self._name], capture_output=True)
        if self._process:
            await self._process.wait()

    async def request(self, payload: JsonObject) -> JsonObject:
        process = self._process
        if process is None or process.stdin is None or process.stdout is None or process.stderr is None:
            raise InfraError("session is not running")
        async with self._lock:
            process.stdin.write(canonical_json(payload).encode() + b"\n")
            await process.stdin.drain()
            line = await asyncio.wait_for(process.stdout.readline(), timeout=60)
            if not line:
                detail = (await process.stderr.read()).decode(errors="replace")[-2000:]
                raise InfraError(f"session exited: {detail}")
        reply: JsonObject = json.loads(line)
        return reply

    async def tools(self) -> list[ToolSpec]:
        return [ToolSpec.from_json(t) for t in (await self.request({"op": "describe"}))["tools"]]

    async def call(self, call: ToolCall) -> ToolResult:
        return ToolResult.from_json(await self.request({"op": "call", **call.to_json()}))

    async def leave(self, player: int) -> None:
        await self.request({"op": "leave", "player": player})

    async def export(self) -> JsonObject:
        """The trusted record of play, written by the session itself."""
        return await self.request({"op": "export"})


class Workspace:
    """A container with a shell for the agent."""

    def __init__(self, image: str, workdir: str) -> None:
        self._name = f"cge-workspace-{uuid.uuid4().hex[:10]}"
        self._image = image
        self._workdir = workdir

    def __enter__(self) -> Self:
        docker("run", "-d", "--rm", "--init", "--name", self._name, *LIMITS, "-w", self._workdir,
               self._image, "sleep", "infinity")  # fmt: skip
        return self

    def __exit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        subprocess.run(["docker", "rm", "-f", self._name], capture_output=True)

    def bash(self, command: str, timeout_sec: int = 120) -> tuple[int, str]:
        """Run a command. The time limit is enforced inside the container, so nothing is left behind."""
        done = docker_exec(
            self._name, ["timeout", "-k", "5", str(timeout_sec), "bash", "-lc", command], timeout_sec + 30
        )
        text = (done.stdout + done.stderr).decode(errors="replace")
        if len(text) > OUTPUT_LIMIT:
            half = OUTPUT_LIMIT // 2
            text = f"{text[:half]}\n[{len(text) - OUTPUT_LIMIT} characters cut]\n{text[-half:]}"
        return done.returncode, text

    def read(self, path: str) -> bytes:
        done = docker_exec(self._name, ["cat", "--", path], 30)
        if done.returncode != 0:
            raise FileNotFoundError(path)
        return done.stdout

    def copy_in(self, source: Path, target: str) -> None:
        docker("cp", str(source), f"{self._name}:{target}")

    def copy_out(self, source: str, target: Path) -> bool:
        """False when the agent never made the file."""
        if docker_exec(self._name, ["test", "-e", source], 30).returncode != 0:
            return False
        docker("cp", f"{self._name}:{source}", str(target))
        return True


def docker_exec(name: str, command: Sequence[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(["docker", "exec", name, *command], capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        raise InfraError(f"docker exec did not return: {error}") from error


def verify(image: str, submission: Path, output: Path, timeout: float) -> None:
    """Grade in a fresh container that the agent never touched.

    `/submission` is read-only. The verifier must write `/verdict/verdict.json`. Results are copied out rather
    than shared, because on Linux a shared folder would fill with files owned by root.
    """
    name = f"cge-verifier-{uuid.uuid4().hex[:10]}"
    try:
        docker("run", "--name", name, *LIMITS, "-v", f"{submission}:/submission:ro", "-v", "/verdict", image,
               timeout=timeout)  # fmt: skip
        docker("cp", f"{name}:/verdict/.", str(output))
    finally:
        subprocess.run(["docker", "rm", "-f", "-v", name], capture_output=True)
