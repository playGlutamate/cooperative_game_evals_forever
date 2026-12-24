"""Docker or Podman, through their command lines. Nothing here knows about games."""

from __future__ import annotations

import contextlib
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import IO

from playtester.containers.errors import ContainerError

LABEL = "playtester"
# By default every build adds a note of its own to the image, so that building it again replaces it. While
# that happens the image has no name for a moment, and whoever starts it then does not find it.
PLAIN_BUILDS = {"BUILDX_NO_DEFAULT_ATTESTATIONS": "1"}
CHUNK = 64 * 1024
# Kept from each end of what a command prints, however much that is.
KEPT_OUTPUT = 128 * 1024
NO_ENGINE = (
    "install Docker (https://docs.docker.com/get-docker/) or Podman, or run the game without a container: "
    'use = "none" under [container] in playtester.toml'
)


@dataclass(frozen=True)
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
            while chunk := os.read(self._pipe.fileno(), CHUNK):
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


def run_bounded(
    command: Sequence[str], timeout: float, keep: int = KEPT_OUTPUT, env: dict[str, str] | None = None
) -> Output:
    """Raises TimeoutError if the command, or whatever holds its output open, does not end in time."""
    process = subprocess.Popen(
        command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    assert process.stdout is not None and process.stderr is not None
    out, err = Drain(process.stdout, keep), Drain(process.stderr, keep)
    deadline = time.monotonic() + timeout
    try:
        code = process.wait(timeout)
        # The last output may still be on its way when the program ends, so there is always a moment for it.
        stdout = out.result(max(1.0, deadline - time.monotonic()))
        stderr = err.result(max(1.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired as error:
        raise TimeoutError(f"no end after {timeout:.0f} seconds") from error
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    return Output(code, stdout, stderr, out.dropped + err.dropped)


@dataclass(frozen=True)
class Engine:
    """A container program that answers, and the machine that it runs containers on."""

    name: str
    cpus: int = 0
    memory: int = 0
    architecture: str = ""

    def run(self, *arguments: str, timeout: float = 120) -> Output:
        try:
            done = run_bounded([self.name, *arguments], timeout, env={**os.environ, **PLAIN_BUILDS})
        except (TimeoutError, OSError) as error:
            raise ContainerError(f"{self.name} {arguments[0]}: {error}", f"restart {self.name}") from error
        if done.returncode != 0:
            said = done.stderr.decode(errors="replace").strip()[-2000:]
            raise ContainerError(f"{self.name} {arguments[0]} failed: {said}")
        return done

    def require(self) -> None:
        """Raises if the engine is in trouble. A container that hangs or is gone is the agent's doing."""
        self.run("version", "--format", "{{.Server.Version}}", timeout=30)

    def remove(self, container: str, *flags: str) -> None:
        """Succeeds if it is gone already."""
        with contextlib.suppress(subprocess.TimeoutExpired):
            subprocess.run([self.name, "rm", "-f", *flags, container], capture_output=True, timeout=60)

    def has_image(self, image: str) -> bool:
        return subprocess.run([self.name, "image", "inspect", image], capture_output=True).returncode == 0

    def follow(self, command: Sequence[str], say: Callable[[str], None], env: dict[str, str]) -> Output:
        """Runs a long command and passes on each line that it prints."""
        process = subprocess.Popen(
            [self.name, *command], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
        )  # fmt: skip
        assert process.stdout is not None
        last: list[str] = []
        try:
            for line in process.stdout:
                say(line.rstrip())
                last = [*last[-39:], line]
            process.wait()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        return Output(process.returncode, "".join(last).encode())


def _machine(architecture: str) -> str:
    names = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}
    return names.get(architecture.lower(), architecture.lower())


def this_machine() -> str:
    return _machine(platform.machine())


def _ask(name: str) -> Engine:
    if shutil.which(name) is None:
        raise ContainerError(f"{name} is not installed", NO_ENGINE)
    try:
        done = run_bounded([name, "info", "--format", "{{json .}}"], 30)
    except (TimeoutError, OSError) as error:
        raise ContainerError(f"{name} does not answer: {error}", f"start or restart {name}") from error
    try:
        info = json.loads(done.stdout)
    except ValueError:
        info = {}
    # Also when `docker` is another name for Podman, as on Fedora.
    if "host" in info:
        host = info["host"]
        return Engine(name, int(host["cpus"]), int(host["memTotal"]), _machine(host["arch"]))
    if not info.get("NCPU"):
        said = "; ".join(info.get("ServerErrors") or []) or done.stderr.decode(errors="replace").strip()
        fix = "start Docker Desktop" if sys.platform in ("win32", "darwin") else "sudo systemctl start docker"
        if "permission denied" in said.lower():
            fix = "sudo usermod -aG docker $USER, then log out and in again"
        raise ContainerError(f"{name} is installed, but it does not run: {said[-500:]}", fix)
    if info.get("OSType") != "linux":
        raise ContainerError(
            "Docker is set to Windows containers, and games run in Linux ones",
            "right-click the Docker icon near the clock and choose `Switch to Linux containers`",
        )
    return Engine(name, int(info["NCPU"]), int(info["MemTotal"]), _machine(info["Architecture"]))


def find_engine(wanted: str = "auto") -> Engine:
    """`auto` takes Docker, then Podman. Raises ContainerError with what to do if neither answers."""
    if wanted != "auto":
        return _ask(wanted)
    first: ContainerError | None = None
    for name in ("docker", "podman"):
        try:
            return _ask(name)
        except ContainerError as error:
            # An engine that is there but does not run is the better hint than one that is not installed.
            if first is None or shutil.which(name):
                first = error
    assert first is not None
    if not any(shutil.which(name) for name in ("docker", "podman")):
        raise ContainerError("neither Docker nor Podman is installed", NO_ENGINE)
    raise first
