"""A program that answers one line of JSON with another, for as long as somebody plays it.

It may run anywhere: `container_session` puts it into a container, and a test may use any command.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import uuid
from collections.abc import Callable, Sequence
from types import TracebackType
from typing import Any, Self

from playtester.containers.engine import Engine
from playtester.containers.errors import ContainerError

MAX_LINE = 32 * 1024 * 1024
ANSWER_SECONDS = 60.0


class LineSession:
    """Raises ContainerError for whatever the program does wrong, since a player cannot be to blame for it."""

    def __init__(
        self, command: Sequence[str], *, end: Callable[[], None], seconds: float = ANSWER_SECONDS
    ) -> None:
        self._command = command
        self._end = end
        self._seconds = seconds
        self._process: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> Self:
        self._process = await asyncio.create_subprocess_exec(
            *self._command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE, limit=MAX_LINE,
        )  # fmt: skip
        return self

    async def __aexit__(
        self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        await asyncio.to_thread(self._end)
        if self._process:
            await self._process.wait()

    async def request(self, message: dict[str, Any]) -> dict[str, Any]:
        # Arguments that are not JSON, such as NaN, are the player's mistake and must not end the run.
        text = json.dumps(message, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        # A player that runs out of time mid-call must not leave its reply for the next request to read.
        return await asyncio.shield(asyncio.ensure_future(self._exchange(text.encode() + b"\n")))

    async def _exchange(self, line: bytes) -> dict[str, Any]:
        process = self._process
        if process is None or process.stdin is None or process.stdout is None or process.stderr is None:
            raise ContainerError("session is not running")
        async with self._lock:
            try:
                process.stdin.write(line)
                await process.stdin.drain()
                answer = await asyncio.wait_for(process.stdout.readline(), timeout=self._seconds)
            except TimeoutError as error:
                raise ContainerError(f"session did not answer in {self._seconds:.0f} seconds") from error
            except (OSError, ValueError) as error:
                raise ContainerError(f"session cannot be reached: {error}") from error
            if not answer:
                detail = (await process.stderr.read()).decode(errors="replace")[-2000:]
                raise ContainerError(f"session exited: {detail}")
        try:
            reply: dict[str, Any] = json.loads(answer)
        except ValueError as error:
            raise ContainerError(f"session wrote something that is not JSON: {answer[:200]!r}") from error
        return reply


def container_session(engine: Engine, image: str, options: Sequence[str], prefix: str) -> LineSession:
    """The image's own program, with a file system that it cannot change. `options` hold its limits."""
    name = f"{prefix}-{uuid.uuid4().hex[:10]}"
    command = [engine.name, "run", "-i", "--rm", "--read-only", "--name", name, *options, image]

    def end() -> None:
        # Without a time limit: a container that stays would go on using this machine.
        subprocess.run([engine.name, "rm", "-f", name], capture_output=True)

    return LineSession(command, end=end)
