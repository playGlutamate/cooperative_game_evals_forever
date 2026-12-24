"""Starting programs, and what an error says when one fails."""

import shutil
import subprocess
import sys
import time

import pytest

from playtester.game import GameNotStarted
from playtester.programs import startable


def test_windows_finds_npm_by_its_whole_name(monkeypatch: pytest.MonkeyPatch) -> None:
    known = {"npm": r"C:\node\npm.CMD"}
    monkeypatch.setattr(shutil, "which", lambda name, path=None: known.get(name))
    monkeypatch.setattr(sys, "platform", "win32")
    assert startable(["npm", "run", "dev"]) == [known["npm"], "run", "dev"]
    assert startable(["nothing"]) == ["nothing"]
    monkeypatch.setattr(sys, "platform", "linux")
    assert startable(["npm", "run", "dev"]) == ["npm", "run", "dev"]


def test_an_error_shows_what_the_program_said_last() -> None:
    assert str(GameNotStarted("It ended.", "Look.", log="first\nno such port\n")).endswith("no such port")
    assert str(GameNotStarted("It ended.")) == "It ended."


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows needs this")
@pytest.mark.parametrize("held", [True, False])
def test_on_windows_a_program_ends_with_what_it_started(tmp_path, held: bool) -> None:
    from playtester.programs import end_all, hold

    beats = tmp_path / "beats"
    beat = "import sys, time\nwhile True:\n    open(sys.argv[1], 'a').write('x'); time.sleep(0.05)"
    start = (
        "import subprocess, sys; sys.stdin.readline(); subprocess.run([sys.executable, '-c', *sys.argv[1:]])"
    )
    process = subprocess.Popen([sys.executable, "-c", start, beat, str(beats)], stdin=subprocess.PIPE)
    if held:
        hold(process)
    assert process.stdin is not None
    process.stdin.write(b"\n")
    process.stdin.flush()
    end = time.monotonic() + 20
    while not beats.exists() and time.monotonic() < end:
        time.sleep(0.05)
    end_all(process)
    assert process.poll() is not None
    size = beats.stat().st_size
    time.sleep(0.5)
    assert beats.stat().st_size == size
