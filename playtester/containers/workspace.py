"""A shell for an agent that changes a game, and a grader that this agent never touched.

The agent works on a copy of the folder, so the person's own files stay as they are until they take its work.
"""

from __future__ import annotations

import contextlib
import os
import posixpath
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import uuid
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from playtester.containers import files
from playtester.containers.box import (
    HOME,
    IN_CONTAINER,
    PLAYER,
    SECRET,
    WITH_NETWORK,
    Isolation,
    Limits,
    container_options,
)
from playtester.containers.engine import KEPT_OUTPUT, Drain, Engine, Output, find_engine, run_bounded
from playtester.containers.errors import ContainerError
from playtester.containers.images import ensure_image, say_on_stderr

if sys.platform == "win32":
    from playtester.programs import end_all

FOLDER = "/workspace"
OUTPUT_LIMIT = 16_000
TIMED_OUT = 124
COPY_SECONDS = 600
# The system takes no longer one, and says so with an exception.
MOST_COMMAND_BYTES = 120_000
LOCAL_NOTICE = (
    "The agent's shell runs directly on this machine, without a container. It works on a copy of the folder, "
    "but nothing stops its commands from reading or changing your other files, or from using the network."
)
# Holds the container open for as long as somebody holds its input: us.
WAIT = "cat >/dev/null"


def shorten(output: bytes, dropped: int) -> str:
    """The first and the last part of a long output: the cause is often at the start, the error at the end."""
    text = output.decode(errors="replace")
    if len(text) <= OUTPUT_LIMIT and not dropped:
        return text
    half = OUTPUT_LIMIT // 2
    return f"{text[:half]}\n[{len(text) + dropped - OUTPUT_LIMIT} characters cut]\n{text[-half:]}"


class Workspace(ABC):
    """A folder that an agent may change, and a shell in it. `open_workspace` makes one."""

    isolated: bool
    notice: str
    folder: str
    """Where the copy is, as the agent's commands see it. Relative paths start here."""

    def __enter__(self) -> Workspace:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def bash(self, command: str, seconds: int = 120) -> tuple[int, str]:
        """The exit code and what was printed, cut in the middle if it is long. 124 means: out of time."""
        if "\0" in command or len(command.encode()) > MOST_COMMAND_BYTES:
            most = f"{MOST_COMMAND_BYTES // 1000} kB"
            return 2, f"Nothing was done: a command has at most {most} and no zero bytes."
        return self._bash(command, max(1, seconds))

    @abstractmethod
    def _bash(self, command: str, seconds: int) -> tuple[int, str]: ...

    @abstractmethod
    def read(self, path: str, most_bytes: int = 4 * 1024 * 1024) -> bytes:
        """At most `most_bytes` of an ordinary file. Raises FileNotFoundError for anything else."""

    @abstractmethod
    def copy_in(self, source: Path, target: str) -> None: ...

    @abstractmethod
    def copy_out(self, source: str, target: Path, most_bytes: int = files.MOST_BYTES) -> bool:
        """Only ordinary files and folders come out. False if there are none, or TooMuchError if too many."""

    @abstractmethod
    def close(self) -> None: ...


class ContainerShell(Workspace):
    """A shell in a container that runs already. Whoever made it chose its image, its limits and its user."""

    isolated = True
    most_files: int | None = files.MOST_FILES
    """How many files may come out at once. None for any number."""

    def __init__(self, engine: Engine, name: str, folder: str, *, owner: int) -> None:
        self._engine = engine
        self._name = name
        self.folder = folder
        self._owner = owner

    def _exec(self, command: Sequence[str], seconds: float, keep: int = KEPT_OUTPUT) -> Output | None:
        """None if it did not end in time. That is up to the agent, unless the engine is in trouble."""
        try:
            return run_bounded([self._engine.name, "exec", self._name, *command], seconds, keep)
        except TimeoutError:
            self._engine.require()
            return None

    def _bash(self, command: str, seconds: int) -> tuple[int, str]:
        # The time limit is enforced inside too, so that nothing is left behind.
        done = self._exec(["timeout", "-k", "5", str(seconds), "bash", "-lc", command], seconds + 30)
        if done is None:
            return TIMED_OUT, "The command did not end in time."
        return done.returncode, shorten(done.stdout + done.stderr, done.dropped)

    def read(self, path: str, most_bytes: int = 4 * 1024 * 1024) -> bytes:
        # A pipe or a device may never end, so only ordinary files count.
        script = 'test -f "$1" && exec timeout 20 head -c "$2" -- "$1"'
        done = self._exec(
            ["sh", "-c", script, "read", path.replace("\0", ""), str(most_bytes)], 30, keep=most_bytes
        )
        if done is None or done.returncode != 0:
            raise FileNotFoundError(path)
        return done.stdout

    def _whole(self, path: str) -> str:
        return posixpath.join(self.folder, path.replace("\0", ""))

    def copy_in(self, source: Path, target: str) -> None:
        write = files.pack(source.resolve(), self._whole(target).strip("/"), self._owner)
        files.copy_in([self._engine.name, "cp", "-a", "-", f"{self._name}:/"], write, COPY_SECONDS)

    def copy_out(self, source: str, target: Path, most_bytes: int = files.MOST_BYTES) -> bool:
        whole = self._whole(source)
        # Podman would follow a link here, though never out of the container.
        link = self._exec(["test", "-L", whole], 30)
        if link is None or link.returncode == 0:
            return False
        command = [self._engine.name, "cp", f"{self._name}:{whole}", "-"]
        if files.copy_out(
            command, target, most_bytes=most_bytes, seconds=COPY_SECONDS, most_files=self.most_files
        ):
            return True
        self._engine.require()
        return False

    def close(self) -> None:
        subprocess.run([self._engine.name, "rm", "-f", self._name], capture_output=True)


class ContainerWorkspace(ContainerShell):
    """A copy of a folder, and an ordinary user who may change it. It ends when this program does."""

    def __init__(self, engine: Engine, image: str, limits: Limits) -> None:
        name = f"playtester-workspace-{uuid.uuid4().hex[:12]}"
        super().__init__(engine, name, FOLDER, owner=PLAYER)
        self.notice = (
            WITH_NETWORK if limits.network else IN_CONTAINER.replace("The game", "The agent's shell")
        )
        options = [*container_options(limits, engine), "--user", f"{PLAYER}:{PLAYER}", "--name", name]
        options += ["-e", f"HOME={HOME}", "-w", FOLDER, "--init", "--entrypoint", "sh"]
        engine.run("create", *options, image, "-c", WAIT)
        self._holder: subprocess.Popen[bytes] | None = None
        self._clock = threading.Timer(limits.seconds, self.close)
        self._clock.daemon = True

    def start(self, source: Path | None) -> None:
        try:
            with tempfile.TemporaryDirectory(prefix="playtester-empty-") as empty:
                self.copy_in(source or Path(empty), FOLDER)
                self.copy_in(Path(empty), HOME)
            self._holder = subprocess.Popen(
                [self._engine.name, "start", "-a", "-i", self._name],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )  # fmt: skip
            self._wait_until_it_runs()
        except BaseException:
            self.close()
            raise
        self._clock.start()

    def _wait_until_it_runs(self) -> None:
        for _ in range(100):
            shown = self._engine.run("inspect", "--format", "{{.State.Status}}", self._name).stdout.strip()
            if shown == b"running":
                return
            if shown not in (b"created", b"initialized"):
                break
            threading.Event().wait(0.05)
        raise ContainerError("the workspace did not start", "the image needs `sh` and `bash`")

    def close(self) -> None:
        self._clock.cancel()
        super().close()
        if self._holder is not None:
            with contextlib.suppress(OSError):
                self._holder.communicate(timeout=10)


class LocalWorkspace(Workspace):
    isolated = False
    notice = LOCAL_NOTICE

    def __init__(self, source: Path | None) -> None:
        self._shell = shutil.which("bash")
        if self._shell is None:
            raise ContainerError("bash is not installed", "install Git for Windows, or use a container")
        self._temporary = tempfile.TemporaryDirectory(
            prefix="playtester-workspace-", ignore_cleanup_errors=True
        )
        self._root = Path(self._temporary.name).resolve() / "workspace"
        self.folder = str(self._root)
        if source is None:
            self._root.mkdir()
        else:
            shutil.copytree(source, self._root, ignore=shutil.ignore_patterns(*files.LEFT_OUT), symlinks=True)
        self._env = {k: v for k, v in os.environ.items() if not SECRET.search(k)}

    def _bash(self, command: str, seconds: int) -> tuple[int, str]:
        assert self._shell is not None
        process = subprocess.Popen(
            [self._shell, "-c", command], cwd=self._root, env=self._env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
        )  # fmt: skip
        assert process.stdout is not None
        output = Drain(process.stdout, KEPT_OUTPUT)
        late = False
        try:
            process.wait(seconds)
        except subprocess.TimeoutExpired:
            late = True
        # What the command left running in the background ends with it.
        if sys.platform == "win32":
            end_all(process)
        else:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)
        code = process.wait()
        try:
            text = shorten(output.result(5), output.dropped)
        except TimeoutError:
            text = "Something that the command started still holds its output."
        return (TIMED_OUT, text + "\nThe command did not end in time.") if late else (code, text)

    def read(self, path: str, most_bytes: int = 4 * 1024 * 1024) -> bytes:
        place = self._root / path
        if not place.is_file():
            raise FileNotFoundError(path)
        with place.open("rb") as file:
            return file.read(most_bytes)

    def copy_in(self, source: Path, target: str) -> None:
        place = self._root / target
        if source.is_dir():
            shutil.copytree(source, place, dirs_exist_ok=True)
        else:
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, place)

    def copy_out(self, source: str, target: Path, most_bytes: int = files.MOST_BYTES) -> bool:
        place = self._root / source
        if place.is_symlink() or not place.exists():
            return False
        # Through the same sieve as from a container, so that a link never leads anywhere else.
        with tempfile.TemporaryFile() as stream:
            files.pack(place, "x", 0)(stream)
            stream.seek(0)
            return files.unpack(stream, target, most_bytes=most_bytes)

    def close(self) -> None:
        self._temporary.cleanup()


def open_workspace(
    folder: Path | str | None = None,
    *,
    isolation: Isolation = "auto",
    image: str = "base",
    dockerfile: Path | None = None,
    packages: Sequence[str] = (),
    limits: Limits | None = None,
    say: Callable[[str], None] = say_on_stderr,
) -> Workspace:
    """A shell on a copy of `folder`, without `.git`, for an agent that changes a game."""
    source = None if folder is None else Path(folder).resolve()
    if source is not None and not source.is_dir():
        raise ContainerError(f"there is no folder {source}")
    if isolation == "none":
        return LocalWorkspace(source)
    engine = find_engine(isolation)
    ready = ensure_image(engine, image, packages=packages, dockerfile=dockerfile, say=say)
    workspace = ContainerWorkspace(engine, ready, limits or Limits())
    workspace.start(source)
    return workspace


def judge(
    engine: Engine,
    image: str,
    options: Sequence[str],
    submission: Path,
    output: Path,
    *,
    seconds: float,
    prefix: str = "playtester-judge",
) -> None:
    """Run an image's own program as the grader, in a fresh container that the agent never touched.

    `/submission` is read-only. The results that it leaves in `/verdict` are copied out rather than shared,
    because on Linux a shared folder would fill with files owned by root. `options` hold its limits. Raises
    ContainerError if the program fails: a grader that breaks says nothing about the work.
    """
    name = f"{prefix}-{uuid.uuid4().hex[:10]}"
    try:
        shown = ["-v", f"{submission}:/submission:ro", "-v", "/verdict"]
        engine.run("run", "--name", name, *options, *shown, image, timeout=seconds)
        engine.run("cp", f"{name}:/verdict/.", str(output))
    finally:
        engine.remove(name, "-v")


def grade(
    command: Sequence[str],
    submission: Path,
    output: Path,
    *,
    folder: Path | None = None,
    env: Mapping[str, str] | None = None,
    isolation: Isolation = "auto",
    image: str = "base",
    dockerfile: Path | None = None,
    packages: Sequence[str] = (),
    limits: Limits | None = None,
    say: Callable[[str], None] = say_on_stderr,
) -> tuple[int, str]:
    """Judge what an agent handed in, with a program that the agent never saw. Exit code and printed text.

    The program finds the submission in the folder PLAYTESTER_SUBMISSION, starts in a copy of `folder`, and
    leaves its results in PLAYTESTER_VERDICT. They are copied to `output`. The container is new and gone
    afterwards, so nothing that the agent did to its own can change the result.
    """
    limits = limits or Limits(seconds=600)
    with open_workspace(
        folder,
        isolation=isolation,
        image=image,
        dockerfile=dockerfile,
        packages=packages,
        limits=limits,
        say=say,
    ) as judge:
        root = os.path.dirname(judge.folder.rstrip("/\\")) if not judge.isolated else ""
        places = {"PLAYTESTER_SUBMISSION": f"{root}/submission", "PLAYTESTER_VERDICT": f"{root}/verdict"}
        judge.copy_in(submission, places["PLAYTESTER_SUBMISSION"])
        with tempfile.TemporaryDirectory(prefix="playtester-empty-") as empty:
            judge.copy_in(Path(empty), places["PLAYTESTER_VERDICT"])
        words = [f"{name}={value}" for name, value in {**(env or {}), **places}.items()]
        result = judge.bash(shell_line(["env", *words, *command]), int(limits.seconds))
        judge.copy_out(places["PLAYTESTER_VERDICT"], output)
    return result


def shell_line(words: Sequence[str]) -> str:
    return shlex.join(words)


__all__ = ["ContainerShell", "Workspace", "grade", "judge", "open_workspace"]
