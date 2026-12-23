"""Docker, with the network off. Every container is labelled, capped and removed after use."""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import stat
import subprocess
import threading
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import IO, Self

from core.errors import InfraError
from core.tasks import REPO, Task
from interfaces import ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject, canonical_json

LIMITS = ("--network", "none", "--memory", "768m", "--cpus", "1", "--pids-limit", "256", "--label", "cge=1")
MAX_LINE = 32 * 1024 * 1024
OUTPUT_LIMIT = 16_000
SESSION_TIMEOUT = 60.0
TIMED_OUT = 124
MAX_DEPTH = 64
CHUNK = 64 * 1024
# Kept from each end of what a command prints. Far more than OUTPUT_LIMIT, so the cut is always in the middle.
KEPT_OUTPUT = 128 * 1024
MAX_COPY_BYTES = 256 * 1024 * 1024
# Checked before copying: a sparse file that takes no room in the container would fill the disk outside it.
CAN_BE_COPIED = """
test -f "$1" || test -d "$1" || exit 1
test -z "$(find "$1/" -mindepth "$2" -print -quit 2>/dev/null)" || exit 1
test "$(du -sb "$1" | cut -f1)" -le "$3"
"""


def _environment() -> dict[str, str]:
    """By default every build adds a note of its own to the image, so that building it again replaces it.

    While that happens the image has no name for a moment, and an attempt that starts then does not find it.
    """
    return {**os.environ, "BUILDX_NO_DEFAULT_ATTESTATIONS": "1"}


def docker(*args: str, timeout: float = 120) -> subprocess.CompletedProcess[bytes]:
    try:
        done = subprocess.run(["docker", *args], capture_output=True, timeout=timeout, env=_environment())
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
        # Arguments that are not JSON, such as NaN, are the agent's mistake and must not end the run.
        line = canonical_json(payload).encode() + b"\n"
        # An agent that runs out of time mid-call must not leave its reply for the next request to read.
        return await asyncio.shield(asyncio.ensure_future(self._exchange(line)))

    async def _exchange(self, line: bytes) -> JsonObject:
        process = self._process
        if process is None or process.stdin is None or process.stdout is None or process.stderr is None:
            raise InfraError("session is not running")
        async with self._lock:
            try:
                process.stdin.write(line)
                await process.stdin.drain()
                answer = await asyncio.wait_for(process.stdout.readline(), timeout=SESSION_TIMEOUT)
            except TimeoutError as error:
                raise InfraError(f"session did not answer in {SESSION_TIMEOUT:.0f} seconds") from error
            except (OSError, ValueError) as error:
                raise InfraError(f"session cannot be reached: {error}") from error
            if not answer:
                detail = (await process.stderr.read()).decode(errors="replace")[-2000:]
                raise InfraError(f"session exited: {detail}")
        try:
            reply: JsonObject = json.loads(answer)
        except ValueError as error:
            raise InfraError(f"session wrote something that is not JSON: {answer[:200]!r}") from error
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
        done = self._exec(["timeout", "-k", "5", str(timeout_sec), "bash", "-lc", command], timeout_sec + 30)
        if done is None:
            return TIMED_OUT, "The command did not end in time."
        text = (done.stdout + done.stderr).decode(errors="replace")
        if len(text) > OUTPUT_LIMIT:
            half = OUTPUT_LIMIT // 2
            cut = len(text) + done.dropped - OUTPUT_LIMIT
            text = f"{text[:half]}\n[{cut} characters cut]\n{text[-half:]}"
        return done.returncode, text

    def read(self, path: str, max_bytes: int) -> bytes:
        """At most `max_bytes` of an ordinary file. Pipes and devices may never end, so they do not count."""
        script = 'test -f "$1" && exec timeout 20 head -c "$2" -- "$1"'
        done = self._exec(["sh", "-c", script, "read", path, str(max_bytes)], 30, keep=max_bytes)
        if done is None or done.returncode != 0:
            raise FileNotFoundError(path)
        return done.stdout

    def copy_in(self, source: Path, target: str) -> None:
        docker("cp", str(source), f"{self._name}:{target}")

    def copy_out(self, source: str, target: Path) -> bool:
        """False when the agent never made the file, or made something that cannot be collected."""
        limits = [str(MAX_DEPTH), str(MAX_COPY_BYTES)]
        found = self._exec(["sh", "-c", CAN_BE_COPIED, "copy", source, *limits], 30)
        if found is None or found.returncode != 0:
            return False
        try:
            docker("cp", f"{self._name}:{source}", str(target))
        except InfraError:
            require_docker()
            if target.is_dir() and not target.is_symlink():
                shutil.rmtree(target)
            else:
                target.unlink(missing_ok=True)
            return False
        return keep_plain_files(target)

    def _exec(self, command: Sequence[str], timeout: float, keep: int = KEPT_OUTPUT) -> Output | None:
        """None if it did not end in time. That is up to the agent, unless Docker is in trouble."""
        try:
            return docker_exec(self._name, command, timeout, keep)
        except InfraError:
            require_docker()
            return None


def require_docker() -> None:
    """Raises if Docker itself is in trouble. A container that hangs or is gone is the agent's doing."""
    docker("version", "--format", "{{.Server.Version}}", timeout=30)


def keep_plain_files(path: Path) -> bool:
    """Remove everything but ordinary files and folders. False when `path` itself had to go.

    `docker cp` keeps links as they are, so a submitted one could lead to the verifier's own reference answer.
    """
    waiting = [path]
    while waiting:
        item = waiting.pop()
        mode = item.lstat().st_mode
        if stat.S_ISDIR(mode):
            # A closed folder could hide a link from us, but not from a verifier that runs as root.
            item.chmod(0o755)
            waiting += item.iterdir()
        elif stat.S_ISREG(mode):
            # Nor could we post a file that we cannot read.
            item.chmod(stat.S_IMODE(mode) | stat.S_IRUSR | stat.S_IWUSR)
        else:
            item.unlink()
    return path.exists()


@dataclass(frozen=True, slots=True)
class Output:
    """What a command printed. If that was very much, `dropped` bytes from the middle are missing."""

    returncode: int
    stdout: bytes = b""
    stderr: bytes = b""
    dropped: int = 0


class Drain(threading.Thread):
    """Reads a pipe to its end but keeps only its first and last `keep` bytes, so nothing fills the memory."""

    def __init__(self, pipe: IO[bytes], keep: int) -> None:
        super().__init__(daemon=True)
        self._pipe, self._keep = pipe, keep
        self._head, self._tail = bytearray(), bytearray()
        self.dropped = 0
        self.start()

    def run(self) -> None:
        with self._pipe:
            while chunk := self._pipe.read1(CHUNK):  # type: ignore[attr-defined]  # Popen's pipes are buffered
                room = self._keep - len(self._head)
                self._head += chunk[:room]
                self._tail += chunk[room:]
                if (extra := len(self._tail) - self._keep) > 0:
                    del self._tail[:extra]
                    self.dropped += extra

    def result(self, timeout: float) -> bytes:
        """Raises TimeoutError if something still holds the pipe open."""
        self.join(max(0.0, timeout))
        if self.is_alive():
            raise TimeoutError("the output did not end")
        return bytes(self._head + self._tail)


def docker_exec(name: str, command: Sequence[str], timeout: float, keep: int = KEPT_OUTPUT) -> Output:
    return run_bounded(["docker", "exec", name, *command], timeout, keep)


def run_bounded(command: Sequence[str], timeout: float, keep: int) -> Output:
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert process.stdout is not None and process.stderr is not None
    out, err = Drain(process.stdout, keep), Drain(process.stderr, keep)
    deadline = time.monotonic() + timeout
    try:
        code = process.wait(timeout)
        # The last output may still be on its way when the program ends, so there is always a moment for it.
        stdout = out.result(max(1.0, deadline - time.monotonic()))
        stderr = err.result(max(1.0, deadline - time.monotonic()))
    except (subprocess.TimeoutExpired, TimeoutError) as error:
        raise InfraError(f"docker exec did not return: {error}") from error
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    return Output(code, stdout, stderr, out.dropped + err.dropped)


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
