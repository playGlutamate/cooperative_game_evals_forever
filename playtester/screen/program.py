"""A Linux program that nobody changed, on a virtual display, whose time stands still while the player
thinks."""

from __future__ import annotations

import ctypes
import mmap
import os
import shutil
import signal
import struct
import subprocess
import tempfile
import time
from collections.abc import Sequence
from functools import cache
from pathlib import Path

from .body import Body, CannotStart, Ended
from .display import BUTTONS, WHEEL_DOWN, WHEEL_LEFT, WHEEL_RIGHT, WHEEL_UP, Display, DisplayError
from .picture import Picture

_READY_MADE = Path("/usr/local/lib/playtester/clock.so")
_LEAST_FRAMES = (
    2  # so many pictures must be drawn before a key is let go: a game reads its keys once for each picture
)
_SLOWEST = 0.05
_HANGS_AFTER = 4.0  # seconds without a new picture, although keys were pressed
_GOOD_RATE = 30.0  # pictures for each second of game time, below which the clock is slowed down
_TICKS = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100


@cache
def clock_library() -> Path | None:
    """The compiled clock.c: the one in the container, or one built here, or None without a C compiler."""
    if _READY_MADE.exists():
        return _READY_MADE
    compiler = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if compiler is None:
        return None
    # A folder of our own and not a shared cache: whoever can write this file runs code in the game.
    target = Path(tempfile.mkdtemp(prefix="playtester-clock-")) / "clock.so"
    source = Path(__file__).with_name("clock.c")
    command = [compiler, "-shared", "-fPIC", "-O2", "-o", str(target), str(source), "-ldl", "-lpthread"]
    built = subprocess.run(command, capture_output=True, check=False)
    return target if built.returncode == 0 else None


class _Clock:
    """The numbers that clock.c reads: game = game_anchor + (real - real_anchor) * speed."""

    def __init__(self, folder: Path) -> None:
        self.path = folder / "clock"
        now = time.monotonic_ns()
        self._real, self._game, self.speed = now, now, 1.0
        self.path.write_bytes(struct.pack("=qqdq", now, now, 1.0, 0))
        self._file = self.path.open("r+b")
        self._page = mmap.mmap(self._file.fileno(), 32)

    @property
    def in_use(self) -> bool:
        return bool(struct.unpack("=q", self._page[24:32])[0])

    def now(self) -> int:
        return self._game + int((time.monotonic_ns() - self._real) * self.speed)

    def go_on(self, game: int, speed: float) -> None:
        """Only while the program is stopped."""
        self._real, self._game, self.speed = time.monotonic_ns(), game, speed
        self._page[0:24] = struct.pack("=qqd", self._real, self._game, speed)

    def close(self) -> None:
        self._page.close()
        self._file.close()


def _processes() -> dict[int, tuple[int, str, int]]:
    """Every process: its parent, its state, and the processor time it used, in ticks."""
    found = {}
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit():
            try:
                fields = (entry / "stat").read_text(errors="replace").rpartition(")")[2].split()
            except OSError:
                continue
            found[int(entry.name)] = (int(fields[1]), fields[0], int(fields[11]) + int(fields[12]))
    return found


def _become_parent_of_orphans() -> None:
    """A launcher script may start the game and end. Then the game becomes our child, so it is still found and
    stopped."""
    ctypes.CDLL(None).prctl(36, 1, 0, 0, 0)  # PR_SET_CHILD_SUBREAPER


class Program(Body):
    engine = "unchanged program"

    def __init__(
        self,
        command: Sequence[str],
        *,
        folder: Path,
        size: tuple[int, int] = (1280, 720),
        stops: bool = True,
        speed: float | None = None,
        start_seconds: float = 110,
    ) -> None:
        """`speed` slows the game's clock down for a slow machine. None finds a good one while the game
        runs."""
        self._command, self._folder, self._size = list(command), folder, size
        self._stops, self._fixed_speed, self._start_seconds = stops, speed, start_seconds
        self._display: Display | None = None
        self._program: subprocess.Popen[bytes] | None = None
        self._home: Path | None = None
        self._clock: _Clock | None = None
        self._ours: set[int] = set()
        self._stopped: list[int] = []
        self._game_at_stop = self._game_at_start = 0
        self._area = (0, 0, *size)  # x, y, width and height of what the program covers of the screen
        self._speed = speed or 1.0
        self._rate = 0.0
        self._measured = (0.0, 0, 0)
        self._last_sign = (0, 0.0)  # how many pictures there were, and for how long there has been no new one
        self._touched = False  # whether a key or a button was pressed since the last new picture
        self._told_of_hang = False
        self._drew_steadily = False

    # ---- start and end ----

    def start(self) -> None:
        self._end_program()
        _become_parent_of_orphans()
        if self._display is None:
            try:
                self._display = Display(*self._size)
            except DisplayError as error:
                raise CannotStart(str(error)) from error
            self._ours = {self._display.pid}
        self._area = (0, 0, *self._size)
        self._last_sign, self._touched, self._told_of_hang = (0, 0.0), False, False
        self._drew_steadily = False
        self._display.let_go()
        self._display.move(self._size[0] // 2, self._size[1] // 2)
        self._home = Path(tempfile.mkdtemp(prefix="playtester-home-"))
        self._clock = _Clock(self._home)
        self._speed = self._fixed_speed or 1.0
        try:
            self._program = subprocess.Popen(
                self._command,
                cwd=self._folder,
                env=self._environment(self._display, self._home, self._clock),
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as error:
            raise CannotStart(f"The program cannot be started: {error}") from error
        self._game_at_start = self._clock.now()
        self._wait_for_picture()

    def _environment(self, display: Display, home: Path, clock: _Clock) -> dict[str, str]:
        hidden = ("PLAYTESTER_", "WAYLAND_", "XDG_")
        env = {name: value for name, value in os.environ.items() if not name.startswith(hidden)}
        env |= {
            "DISPLAY": display.name,
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local/share"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "XDG_RUNTIME_DIR": str(home / ".run"),
        }
        env.setdefault("SDL_AUDIODRIVER", "dummy")
        for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR"):
            Path(env[name]).mkdir(parents=True, mode=0o700)
        library = clock_library() if self._stops else None
        if library is not None:
            env["LD_PRELOAD"] = " ".join(filter(None, [str(library), env.get("LD_PRELOAD", "")]))
            env["PLAYTESTER_CLOCK"] = str(clock.path)
        return env

    def _wait_for_picture(self) -> None:
        """Until there is a window with something in it that has stopped changing much, or has moved for three
        seconds."""
        assert self._display is not None
        end = time.monotonic() + self._start_seconds
        while time.monotonic() < end:
            self._check()
            self._look_at_windows()
            if self._display.windows() and not self._picture().is_blank():
                break
            time.sleep(0.1)
        else:
            if self._display.windows():
                return  # A black picture. The player is told so, and may know a key that helps.
            raise CannotStart(f"The program opened no window in {self._start_seconds:.0f} seconds.")
        still, last = 0, self._picture()
        self._measure()
        for _ in range(30):
            self._nap(0.1)
            self._look_at_windows()
            now = self._picture()
            still = still + 1 if now.changed(last) < 0.005 else 0
            last = now
            if still >= 10:
                break
        self._measure()

    def close(self) -> None:
        self._end_program()
        if self._display is not None:
            self._display.close()
            self._display = None

    def _end_program(self) -> None:
        for _ in range(20):
            family = self._family()
            if not family:
                break
            for pid in family:
                self._signal(pid, signal.SIGKILL)
            time.sleep(0.02)
            self._collect_orphans()
        self._stopped = []
        if self._program is not None:
            self._program.wait()
            self._program = None
        if self._clock is not None:
            self._clock.close()
            self._clock = None
        if self._home is not None:
            shutil.rmtree(self._home, ignore_errors=True)
            self._home = None

    # ---- the family of processes ----

    def _family(self) -> list[int]:
        """The program and everything it started, the living ones only."""
        everyone = _processes()
        children: dict[int, list[int]] = {}
        for pid, (parent, _, _) in everyone.items():
            children.setdefault(parent, []).append(pid)
        family, queue = [], [pid for pid in children.get(os.getpid(), []) if pid not in self._ours]
        while queue:
            pid = queue.pop()
            queue.extend(children.get(pid, []))
            if everyone[pid][1] not in "ZX":
                family.append(pid)
        return family

    def _collect_orphans(self) -> None:
        for pid, (parent, state, _) in _processes().items():
            mine = self._program is not None and pid == self._program.pid
            if parent == os.getpid() and state == "Z" and not mine and pid not in self._ours:
                try:
                    os.waitpid(pid, os.WNOHANG)
                except ChildProcessError:
                    continue

    @staticmethod
    def _signal(pid: int, number: int) -> None:
        try:
            os.kill(pid, number)
        except ProcessLookupError:
            return

    def _check(self) -> None:
        """Raise Ended if the program is gone."""
        assert self._program is not None
        code = self._program.poll()
        if code is None or (code == 0 and self._family()):
            return
        if code == 0:
            raise Ended("The program has ended by itself.", 0)
        how = f"signal {signal.Signals(-code).name}" if code < 0 else f"exit code {code}"
        raise Ended(f"The program has crashed ({how}).", code)

    # ---- time ----

    def freeze(self) -> None:
        self._measure()
        if not self._stops or self._stopped or self._program is None:
            return
        assert self._clock is not None
        stopped: list[int] = []
        for _ in range(10):  # A process may start another one while it is being stopped.
            new = [pid for pid in self._family() if pid not in stopped]
            if not new:
                break
            for pid in new:
                self._signal(pid, signal.SIGSTOP)
            stopped += new
        self._game_at_stop = self._clock.now()
        self._stopped = stopped
        end = time.monotonic() + 0.5
        while time.monotonic() < end:
            states = _processes()
            if all(states[pid][1] in "TtZX" for pid in stopped if pid in states):
                return
            time.sleep(0.001)

    def thaw(self) -> None:
        if not self._stopped:
            return
        assert self._clock is not None
        self._clock.go_on(self._game_at_stop, self._speed if self._clock.in_use else 1.0)
        stopped, self._stopped = self._stopped, []
        for pid in reversed(stopped):
            self._signal(pid, signal.SIGCONT)
        self._start_measuring()

    def time(self) -> float:
        if self._clock is None:
            return 0.0
        now = self._game_at_stop if self._stopped else self._clock.now()
        return (now - self._game_at_start) / 1e9

    def run(self, seconds: float) -> None:
        assert self._clock is not None and self._display is not None
        frames, end = self._display.frames(), self.time() + seconds
        started = time.monotonic()
        while (left := end - self.time()) > 0:
            self._nap(left / self._clock.speed)
        draws = self._display.counts_frames and self._rate > 2
        while draws and self._display.frames() - frames < _LEAST_FRAMES and time.monotonic() - started < 1.5:
            self._nap(0.005)
        self._look_for_signs(time.monotonic() - started)
        self._look_at_windows()

    def _look_for_signs(self, real_seconds: float) -> None:
        assert self._display is not None
        frames, silent = self._display.frames(), self._last_sign[1]
        if frames != self._last_sign[0]:
            self._last_sign, self._touched = (frames, 0.0), False
        elif self._touched:
            self._last_sign = (frames, silent + real_seconds)

    @property
    def _hangs(self) -> bool:
        """It drew pictures all the time, and now draws none, whatever the player does.
        A program that draws only
        when something changes is not meant."""
        assert self._display is not None
        counts = self._display.counts_frames and self._drew_steadily
        return counts and self._last_sign[1] > _HANGS_AFTER

    def problems(self) -> list[str]:
        if not self._hangs or self._told_of_hang:
            return []
        self._told_of_hang = True
        return [
            f"The program seems to hang: no new picture in {self._last_sign[1]:.0f} seconds, despite input."
        ]

    def _nap(self, real_seconds: float) -> None:
        end = time.monotonic() + real_seconds
        while (left := end - time.monotonic()) > 0:
            time.sleep(min(left, 0.25))
            self._check()

    def _start_measuring(self) -> None:
        assert self._display is not None
        states = _processes()
        used = sum(states[pid][2] for pid in self._family() if pid in states)
        self._measured = (time.monotonic(), self._display.frames(), used)

    def _measure(self) -> None:
        """How many pictures the program draws, and whether it would like to draw more. Then its clock is
        slowed down."""
        since, frames, used = self._measured
        length = time.monotonic() - since
        if length < 0.4 or self._display is None or self._clock is None:
            if since == 0:
                self._start_measuring()
            return
        self._start_measuring()
        self._rate = (self._measured[1] - frames) / length
        self._drew_steadily = self._drew_steadily or self._rate > 5
        busy = (self._measured[2] - used) / _TICKS / length
        if self._fixed_speed is not None or not self._display.counts_frames:
            return
        # Few pictures and an idle processor: a menu that is drawn only when something changes. That is no
        # reason.
        wanted = self._rate / _GOOD_RATE if busy > 0.7 and self._rate > 0.5 else self._speed * 2
        self._speed = max(_SLOWEST, min(1.0, wanted))

    # ---- eyes ----

    def _look_at_windows(self) -> None:
        """Give the largest window the keyboard, and find the part of the screen that all windows cover."""
        assert self._display is not None
        if self._display.focus() is None:
            return
        windows = self._display.windows()
        left, top = min(one.x for one in windows), min(one.y for one in windows)
        right, bottom = max(one.x + one.width for one in windows), max(one.y + one.height for one in windows)
        left, top = max(left, 0), max(top, 0)
        right, bottom = min(right, self._size[0]), min(bottom, self._size[1])
        self._area = left, top, right - left, bottom - top

    @property
    def size(self) -> tuple[int, int]:
        return self._area[2:]

    def _picture(self) -> Picture:
        assert self._display is not None
        return self._display.picture(self._area)

    def shot(self) -> Picture:
        return self._picture()

    def notice(self) -> str:
        if self._hangs:
            return "The game has drawn nothing new for some seconds, whatever you did. It may hang."
        if not self._stops:
            return ""
        if self._clock is not None and self._clock.in_use:
            return ""
        return (
            "The game is paused between your actions, but its clock could not be held: it may think that "
            "much time has passed. (Its maker: there is no C compiler here, or the program is statically "
            "linked or 32-bit.)"
        )

    def measures(self) -> dict[str, float]:
        speed = self._clock.speed if self._clock else 1.0
        return {"frames_per_second": round(self._rate / speed, 1), "clock_speed": round(speed, 2)}

    # ---- hands ----

    @property
    def _hands(self) -> Display:
        assert self._display is not None
        return self._display

    def key(self, name: str, *, down: bool) -> None:
        self._touched = True
        self._hands.key(name, down=down)

    def character(self, letter: str, *, down: bool) -> None:
        self._hands.character(letter, down=down)

    def move(self, x: int, y: int) -> None:
        self._hands.move(self._area[0] + x, self._area[1] + y)

    def move_by(self, right: int, down: int) -> None:
        self._hands.move_by(right, down)

    def button(self, name: str, *, down: bool, clicks: int = 1) -> None:
        self._touched = True
        self._hands.button(BUTTONS[name], down=down)

    def wheel(self, right: int, down: int) -> None:
        for steps, forward, back in ((down, WHEEL_DOWN, WHEEL_UP), (right, WHEEL_RIGHT, WHEEL_LEFT)):
            for _ in range(abs(steps)):
                self._hands.button(forward if steps > 0 else back, down=True)
                self._hands.button(forward if steps > 0 else back, down=False)


__all__ = ["CannotStart", "Program", "clock_library"]
