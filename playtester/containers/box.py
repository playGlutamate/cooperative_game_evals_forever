"""Runs one program for as long as somebody plays it, in a container or directly on the machine."""

from __future__ import annotations

import atexit
import contextlib
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import uuid
import weakref
from abc import ABC, abstractmethod
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Literal
from urllib.parse import urlsplit

from playtester.containers import relay
from playtester.containers.engine import LABEL, Engine, Output, find_engine, this_machine
from playtester.containers.errors import ContainerError, ProgramNotStartedError
from playtester.containers.files import copy_in, everybody_can_read, pack
from playtester.containers.images import OURS, ensure_image, say_on_stderr
from playtester.programs import startable

Isolation = Literal["auto", "docker", "podman", "none"]

PACKAGE = Path(__file__).parents[1]
# Where things are inside a container.
GAME = "/game"
LIBRARY = "/opt/playtester"
HOME = "/home/player"
PLAYER = 1001
START_SECONDS = 60
LOG_BYTES = 256 * 1024
SIZE = re.compile(r"^[1-9]\d{1,3}x[1-9]\d{1,3}$")
# What a program on this machine has no business to know. An agent's keys are often in the environment.
SECRET = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)", re.IGNORECASE)

IN_CONTAINER = (
    "The game runs in a container: it cannot reach the internet, your network or your files, except to read "
    "its own folder. A container is not a wall against somebody who attacks it on purpose, so do not run a "
    "game in it that you believe to be malicious."
)
WITH_NETWORK = (
    "The game runs in a container WITH network: it cannot change your files, but it can reach the internet "
    "and your local network."
)
NOT_ISOLATED = (
    "The game runs directly on this machine, without a container: it can read and change your files, use "
    "your network and take all memory, just as when you start it yourself."
)


@dataclass(frozen=True)
class Limits:
    """What a container may use. Without a container only `seconds` counts."""

    memory: str = "4g"
    cpus: float = 4
    processes: int = 512
    seconds: float = 3600
    network: bool = False


HINTS = [
    (
        re.compile(r"EROFS|Read-only file system|read-only file system"),
        "the game writes into its own folder: set writable = true under [container], which gives it a copy",
    ),
    (
        re.compile(r"libhostfxr|You must install (or update )?\.NET"),
        "the container has no .NET: run `dotnet publish -c Release -r linux-x64 --self-contained -o build` "
        "first, and name the program in `build` as `command`",
    ),
    (
        re.compile(r"error while loading shared libraries|cannot open shared object file"),
        "a library is missing: add its Ubuntu package to `packages` under [container]",
    ),
    (
        re.compile(r"version `GLIBC(XX)?_[\d.]+' not found"),
        "the program was built on a newer Linux than the container's Ubuntu 24.04: build it there, or use an "
        "image of your own under [container]",
    ),
]


class Log:
    """The end of what a program printed. It never grows beyond a fixed size."""

    def __init__(self) -> None:
        self._parts: deque[bytes] = deque()
        self._size = 0
        self._lock = threading.Lock()

    def add(self, data: bytes) -> None:
        with self._lock:
            self._parts.append(data)
            self._size += len(data)
            while self._size - len(self._parts[0]) >= LOG_BYTES:
                self._size -= len(self._parts.popleft())

    def last(self, lines: int) -> str:
        with self._lock:
            text = b"".join(self._parts).decode(errors="replace")
        return "\n".join(text.splitlines()[-lines:]) if lines > 0 else ""


class Box(ABC):
    """A running program. `open_box` makes one. Every method may be called from any thread."""

    isolated: bool
    """Whether a container holds the program."""
    where: str
    """`on this machine`, or `in a container (docker)`."""
    notice: str
    """What is and what is not protected, in plain words. Show it to the person when `isolated` is False."""

    def __init__(self) -> None:
        self._log = Log()
        self._ended = threading.Event()
        self._code: int | None = None
        self._reason = ""
        self._closing = threading.Lock()
        self._closed = False
        _open.add(self)

    def __enter__(self) -> Box:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    @property
    def exit_code(self) -> int | None:
        """None while the program runs. Below zero: ended by that signal, as in `subprocess`."""
        return self._code if self._ended.is_set() else None

    @property
    def reason(self) -> str:
        """Why the program was ended from outside, such as too much memory or time. Empty if it was not."""
        return self._reason

    @property
    def hint(self) -> str:
        """What to do about a program that failed, if its last lines show a usual reason. Else empty."""
        said = self.log(200)
        for sign, advice in HINTS:
            if (sign.search(said)) and (self.isolated or "container" not in advice):
                return advice
        return ""

    def log(self, lines: int = 50) -> str:
        """The last lines that the program printed, output and errors together."""
        return self._log.last(lines)

    def wait(self, seconds: float | None = None) -> int | None:
        """Until the program ends, at most `seconds`. The exit code, or None if it still runs."""
        self._ended.wait(seconds)
        return self.exit_code

    @abstractmethod
    def port(self, number: int) -> int:
        """A port on this machine's 127.0.0.1 that leads to `number` on the program's own."""

    def close(self) -> None:
        """Ends the program and everything that it started. Twice is fine."""
        with self._closing:
            if not self._closed:
                self._closed = True
                self._stop()
                self._finish(-int(signal.SIGTERM))
        _open.discard(self)

    @abstractmethod
    def _stop(self) -> None: ...

    def _finish(self, code: int, reason: str = "") -> None:
        if not self._ended.is_set():
            self._code, self._reason = code, self._reason or reason
            self._ended.set()

    def _limit(self, seconds: float) -> None:
        def out_of_time() -> None:
            if not self._ended.wait(seconds):
                self._reason = f"it ran longer than the limit of {seconds:.0f} seconds"
                self.close()

        threading.Thread(target=out_of_time, daemon=True).start()


_open: weakref.WeakSet[Box] = weakref.WeakSet()


@atexit.register
def _close_all() -> None:
    for box in list(_open):
        box.close()


class LocalBox(Box):
    """The program directly on this machine."""

    isolated = False
    where = "on this machine"
    notice = NOT_ISOLATED

    def __init__(
        self, command: Sequence[str], folder: Path, env: Mapping[str, str], limits: Limits, screen: str
    ) -> None:
        super().__init__()
        kept = {k: v for k, v in os.environ.items() if not SECRET.search(k)}
        whole = {**kept, **env}
        if command[0] == sys.executable and any(word.startswith("playtester.") for word in command[1:4]):
            # One of our own modules, which must be found from a checkout too.
            parts = [str(PACKAGE.parent), whole.get("PYTHONPATH", "")]
            whole["PYTHONPATH"] = os.pathsep.join(filter(None, parts))
        self._helpers: list[subprocess.Popen[bytes]] = []
        self._temporary: tempfile.TemporaryDirectory[str] | None = None
        if screen and sys.platform.startswith("linux") and not (kept.keys() & {"DISPLAY", "WAYLAND_DISPLAY"}):
            self._temporary = tempfile.TemporaryDirectory(prefix="playtester-screen-")
            whole["XDG_RUNTIME_DIR"] = self._temporary.name
            try:
                found, self._helpers = relay.start_screen(screen, whole)
            except relay.ScreenError as error:
                self.close()
                raise ContainerError(
                    f"this machine has no screen, and a virtual one is not possible: {error}",
                    "sudo apt install xvfb, or use a container",
                ) from error
            whole = {**whole, **found, **env}
        try:
            self._process = subprocess.Popen(
                startable(command, whole.get("PATH")), cwd=folder, env=whole, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
            )  # fmt: skip
        except OSError as error:
            self.close()
            raise _not_started(command, error.errno, str(error)) from error
        self._watcher = _watch_over([self._process, *self._helpers])
        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()
        threading.Thread(target=self._watch, daemon=True).start()
        self._limit(limits.seconds)

    def _read(self) -> None:
        assert self._process.stdout is not None
        while data := os.read(self._process.stdout.fileno(), relay.CHUNK):
            self._log.add(data)

    def _watch(self) -> None:
        code = self._process.wait()
        # its last words may still be in the pipe. A child that lives on would keep it open for ever
        self._reader.join(1)
        self._finish(code)

    def port(self, number: int) -> int:
        return number

    def _stop(self) -> None:
        if (watcher := getattr(self, "_watcher", None)) is not None:
            watcher.kill()
            watcher.communicate()
        if (process := getattr(self, "_process", None)) is not None:
            _end_group(process)
        for helper in self._helpers:
            _end_group(helper)
        if self._temporary is not None:
            self._temporary.cleanup()


def _watch_over(processes: Sequence[subprocess.Popen[bytes]]) -> subprocess.Popen[bytes] | None:
    """Ends the programs if we are killed. A game's server would else run on, and keep its port."""
    if os.name == "nt":
        return None
    groups = " ".join(f"-{process.pid}" for process in processes)
    # Nobody writes into its input. It ends when we do, however that happens.
    script = f"cat >/dev/null; kill -s TERM -- {groups}; sleep 1; kill -s KILL -- {groups}"
    return subprocess.Popen(
        ["/bin/sh", "-c", script], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, start_new_session=True,
    )  # fmt: skip


def _end_group(process: subprocess.Popen[bytes]) -> None:
    """The program and its children, also when the program itself has ended already."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        for how in (signal.SIGTERM, signal.SIGKILL):
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, how)
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(2)
    process.wait()


class ContainerBox(Box):
    """The program in a container of its own. Everything that it says comes through one pipe."""

    isolated = True

    def __init__(
        self, engine: Engine, image: str, options: Sequence[str], plan: dict[str, Any], limits: Limits,
        reach: Mapping[int, int], files: Sequence[Callable[[str], None]],
    ) -> None:  # fmt: skip
        super().__init__()
        self.notice = WITH_NETWORK if limits.network else IN_CONTAINER
        self.where = f"in a container ({engine.name})"
        self._engine = engine
        self._memory = limits.memory
        self.name = self._name = f"playtester-{uuid.uuid4().hex[:12]}"
        self._answers: deque[dict[str, Any]] = deque()
        self._answered = threading.Condition()
        self._gone = threading.Event()
        self._reach = reach
        command = ["python3", "-I", f"{LIBRARY}/playtester/containers/relay.py"]
        made = [*options, "--name", self._name, image, *command]
        try:
            if files:
                engine.run("create", *made)
                for put in files:
                    put(self._name)
                started = [engine.name, "start", "-a", "-i", self._name]
            else:
                started = [engine.name, "run", *made]
            self._start(started)
            self._expect("ready", image)
            self._link.note(start=plan)
            answer = self._expect("started", image)
        except BaseException:
            self.close()
            raise
        if "failed" in answer:
            self.close()
            raise _not_started(plan["command"], answer.get("errno"), str(answer["failed"]))
        self._limit(limits.seconds)

    def _start(self, command: Sequence[str]) -> None:
        self._process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            # Podman leaves a file `oom` where it was started, when a game has used too much memory.
            cwd=tempfile.gettempdir(),
        )  # fmt: skip
        process = self._process
        assert process.stdin is not None and process.stdout is not None and process.stderr is not None
        self._link = relay.Link(
            process.stdout, process.stdin, first_channel=1, reach=self._connect, on_note=self._note,
            on_log=self._log.add,
        )  # fmt: skip
        self._said = Log()
        errors = process.stderr.fileno()

        def read_errors() -> None:
            while data := os.read(errors, relay.CHUNK):
                self._said.add(data)

        self._reading = threading.Thread(target=read_errors, daemon=True)
        self._reading.start()
        threading.Thread(target=self._run, daemon=True).start()

    def _connect(self, port: int) -> Any:
        """The only way out of the container: to the ports that the caller named."""
        if port not in self._reach:
            raise OSError(f"port {port} is closed")
        return relay.connect_to(self._reach[port])

    def _run(self) -> None:
        self._link.run()
        code = self._process.wait()
        with self._answered:
            self._gone.set()
            self._answered.notify_all()
        self._finish(code, "its container ended")

    def _note(self, note: dict[str, Any]) -> None:
        if "exit" in note:
            memory = f"it used more memory than its limit of {self._memory}" if note.get("memory") else ""
            self._finish(int(note["exit"]), memory)
        with self._answered:
            if len(self._answers) < 16:
                self._answers.append(note)
            self._answered.notify_all()

    def _expect(self, word: str, image: str) -> dict[str, Any]:
        def find() -> dict[str, Any] | None:
            return next((n for n in self._answers if word in n or "failed" in n), None)

        with self._answered:
            self._answered.wait_for(lambda: find() is not None or self._gone.is_set(), START_SECONDS)
            answer = find()
        if answer is not None:
            return answer
        if not self._gone.is_set():
            raise ContainerError(f"the container did not start in {START_SECONDS} seconds")
        self._reading.join(2)
        said = self._said.last(20)
        fix = "read the message above"
        if "python3" in said and ("not found" in said or "no such file" in said):
            fix = f"install python3 in the image {image}, or build it `FROM playtester/screen`"
        elif "relay.py" in said:
            fix = (
                "the engine cannot see this machine's files, as when it runs elsewhere: "
                "set `writable = true` under [container], which copies them"
            )
        raise ContainerError(f"the container did not start: {said}", fix)

    def port(self, number: int) -> int:
        return self._link.listen(0, number)

    def _stop(self) -> None:
        process = getattr(self, "_process", None)
        if process is not None:
            # The relay ends when nobody holds its input, and the whole container with it: the quick way.
            with contextlib.suppress(OSError):
                process.stdin.close()
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(3)
        if process is None or process.poll() is None or self._engine_keeps_it():
            self._engine.remove(self._name, "-v")
        if process is not None:
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(5)
            if process.poll() is None:
                process.kill()
                process.wait()

    def _engine_keeps_it(self) -> bool:
        """`--rm` takes the container away when it ends. Make sure of it when something went wrong."""
        return bool(self._process.returncode)


def _not_started(command: Sequence[str], number: int | None, said: str) -> ProgramNotStartedError:
    import errno

    program = command[0]
    if number == errno.EACCES:
        fix = f"chmod +x {program} (a download or a build service often drops that mark)"
    elif number == errno.ENOENT:
        fix = "correct `command` under [game]; it starts from the game's folder"
    elif number == errno.ENOEXEC:
        fix = "give a program for Linux, or a script that starts with a line such as #!/bin/sh"
    else:
        fix = "try the same command by hand"
    return ProgramNotStartedError(f"{program} could not be started: {said}", fix)


# The machine that a Linux program was built for, from the first bytes of its file.
ELF_MACHINES = {62: "amd64", 183: "arm64"}


def look_at(program: Path) -> str:
    """`amd64` or `arm64` for a Linux program, else empty. Raises if it is a program for another system."""
    try:
        with program.open("rb") as file:
            start = file.read(20)
    except OSError:
        return ""
    if start[:4] == b"\x7fELF":
        return ELF_MACHINES.get(int.from_bytes(start[18:20], "little"), "")
    system = "Windows" if start[:2] == b"MZ" else ""
    if start[:4] in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
        system = "macOS"
    if system:
        raise ProgramNotStartedError(
            f"{program.name} is a program for {system}, and containers run Linux programs",
            'export the game for Linux, or run it here without a container: use = "none" under [container]',
        )
    return ""


def _find_program(command: Sequence[str], folder: Path) -> list[str]:
    """`Game.x86_64` means the file in the folder, even though a shell would want `./Game.x86_64`."""
    if not command:
        raise ProgramNotStartedError("there is no command to start the game", "set `command` under [game]")
    program = Path(command[0])
    if not program.is_absolute() and (folder / program).is_file():
        return [str(folder / program), *command[1:]]
    if command[0] in ("python", "python3"):
        # The Python that runs us, so that a game finds the same packages. A container has its own.
        return [sys.executable, *command[1:]]
    return list(command)


def _is_program(path: Path) -> bool:
    try:
        return path.is_file() and os.access(path, os.X_OK)
    except (OSError, ValueError):
        return False


def _shown(program: Path, places: Sequence[Path]) -> bool:
    return any(place in (program, *program.parents, *program.resolve().parents) for place in places)


def _inside(argument: str, places: Mapping[Path, str]) -> str:
    """The same path as the container sees it, if it lies in something that is mounted."""
    path = Path(argument)
    for outside, inside in places.items():
        for whole in (path, path.resolve()) if path.is_absolute() else ():
            if whole == outside or outside in whole.parents:
                return str(PurePosixPath(inside, *whole.relative_to(outside).parts))
        # Also in the middle, as in --path=/home/me/game or in a list written as JSON.
        argument = re.sub(re.escape(str(outside)) + r"(?=[/\"']|$)", inside, argument)
    return argument


def address_port(address: str) -> int:
    """From `127.0.0.1:41873` or `ws://127.0.0.1:41873/path`."""
    try:
        port = urlsplit(address if "://" in address else f"tcp://{address}").port
    except ValueError:
        port = None
    if port is None:
        raise ContainerError(f"{address!r} is not an address", "write host:port, such as 127.0.0.1:41873")
    return port


def container_options(limits: Limits, engine: Engine, beside: Box | None = None) -> list[str]:
    """What every container of ours gets: limits, no rights, no network, and nothing left behind."""
    options = [
        "-i", "--rm", "--label", f"{LABEL}=box", "--log-driver", "none",
        "--memory", limits.memory, "--memory-swap", limits.memory, "--pids-limit", str(limits.processes),
        "--cpus", f"{min(limits.cpus, engine.cpus):g}",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
    ]  # fmt: skip
    if isinstance(beside, ContainerBox):
        # The same closed loopback: they reach each other, and still nothing else.
        options += ["--network", f"container:{beside.name}"]
    elif not limits.network:
        options += ["--network", "none"]
    if engine.name == "podman":
        # Fedora and its relatives would else close every mounted folder to the container.
        options += ["--security-opt", "label=disable"]
    return options


def open_box(
    command: Sequence[str],
    *,
    folder: Path | str = ".",
    env: Mapping[str, str] | None = None,
    address: str | None = None,
    isolation: Isolation = "auto",
    image: str = "screen",
    dockerfile: Path | None = None,
    packages: Sequence[str] = (),
    mounts: Sequence[Path] = (),
    beside: Box | None = None,
    screen: str = "1280x720",
    writable: bool = False,
    limits: Limits | None = None,
    say: Callable[[str], None] = say_on_stderr,
) -> Box:
    """Start a program, and keep it until `close`.

    `address` is where you listen on this machine, as `127.0.0.1:41873` or `ws://127.0.0.1:41873/path`. The
    program gets it as PLAYTESTER_ADDRESS and can connect to it, although a container has no network.

    `folder` is the only thing of yours that a container sees, at `/game`, and it cannot change it. With
    `writable` it gets a copy that it can change and that is thrown away. `mounts` are more files or folders
    to show; use their paths on this machine in `command`. A program that `command` names with its whole path,
    such as an engine's own, is shown by itself, and so is one that is the whole value of a variable in `env`.

    `beside` is another box, such as the game's server: on 127.0.0.1 both reach each other.

    `isolation="none"` starts the program directly on this machine; show `notice` to the person then.
    `screen` is the size of a virtual screen, or empty for none.
    """
    limits = limits or Limits()
    folder = Path(folder).resolve()
    if not folder.is_dir():
        raise ContainerError(f"there is no folder {folder}", "correct `folder` under [game]")
    if screen and not SIZE.match(screen):
        raise ContainerError(f"{screen!r} is not a size", "write width x height, such as 1280x720")
    given = dict(env or {})
    if address is not None:
        given.setdefault("PLAYTESTER_ADDRESS", address)
    command = _find_program(command, folder)
    if isolation == "none":
        return LocalBox(command, folder, given, limits, screen)
    built_for = (
        look_at(Path(shutil.which(command[0]) or command[0])) if Path(command[0]).is_absolute() else ""
    )
    if command[0] == sys.executable:
        command, built_for = ["python3", *command[1:]], ""
    # Programs of this machine that the caller names, such as the engine itself.
    named = [] if command[0] == "python3" else [command[0]]
    for word in [*named, *(value for name, value in given.items() if name != "PATH")]:
        program = Path(word)
        if program.is_absolute() and not _shown(program, [folder, PACKAGE, *mounts]) and _is_program(program):
            mounts = [*mounts, program]
    engine = find_engine(isolation)
    platform = f"linux/{built_for}" if built_for and built_for != engine.architecture else ""
    if platform:
        say(f"This game is built for {built_for} and will be slow: the machine is {engine.architecture}.")
    image = ensure_image(
        engine, image, packages=packages, dockerfile=dockerfile, platform=platform, say=say
    )  # fmt: skip
    places: dict[Path, str] = {folder: GAME}
    for i, path in enumerate(mounts):
        whole = path.resolve()
        if not whole.exists():
            raise ContainerError(f"there is no {path}", "correct `mounts` under [container]")
        places[whole] = f"/mnt/{i}/{whole.name}"
    options = container_options(limits, engine, beside)
    options += ["--user", f"{PLAYER}:{PLAYER}", "--shm-size", "512m"]
    if platform:
        options += ["--platform", platform]
    files: list[Callable[[str], None]] = []
    shown = {**places, PACKAGE: f"{LIBRARY}/playtester"}
    if writable or not everybody_can_read(folder):
        files = [_copier(engine, path, inside) for path, inside in shown.items()]
    else:
        options += ["--read-only"]
        for path, inside in shown.items():
            options += ["--mount", f"type=bind,source={path},target={inside},readonly"]
    for place in ("/tmp", HOME):
        options += ["--tmpfs", f"{place}:rw,exec,nosuid,nodev,mode=1777"]
    ports = [address_port(address)] if address is not None else []
    seen = {name: _inside(value, places) for name, value in given.items()}
    if "PYTHONPATH" in seen:
        # Folders of this machine mean nothing there, except in our own package, which always comes first.
        ours = {PACKAGE: f"{LIBRARY}/playtester"}
        parts = [_inside(part, ours) for part in seen["PYTHONPATH"].split(os.pathsep)]
        kept = [part for part in parts if part.startswith((GAME, "/mnt/", f"{LIBRARY}/playtester/"))]
        seen["PYTHONPATH"] = ":".join([LIBRARY, *kept])
    plan = {
        "command": [_inside(argument, places) for argument in command],
        "cwd": GAME,
        "env": {
            "HOME": HOME, "USER": "player", "LOGNAME": "player",
            "PATH": "/usr/local/bin:/usr/bin:/bin:/usr/games",
            "XDG_RUNTIME_DIR": "/tmp/runtime", "PYTHONPATH": LIBRARY, **seen,
        },
        "ports": ports,
        "screen": screen,
    }  # fmt: skip
    return ContainerBox(engine, image, options, plan, limits, {p: p for p in ports}, files)


def _copier(engine: Engine, path: Path, inside: str) -> Callable[[str], None]:
    def put(container: str) -> None:
        write = pack(path, inside.lstrip("/"), PLAYER)
        copy_in([engine.name, "cp", "-a", "-", f"{container}:/"], write, 600)

    return put


__all__ = ["OURS", "Box", "Isolation", "Limits", "Output", "address_port", "open_box", "this_machine"]
