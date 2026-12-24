"""The box, the workspace and the grader, both in a container and directly on this machine."""

import contextlib
import hashlib
import http.client
import json
import os
import platform
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
import zipfile
from contextlib import closing
from pathlib import Path

import pytest

from playtester.containers import (
    ContainerError,
    Limits,
    ProgramNotStartedError,
    find_engine,
    grade,
    open_box,
    open_workspace,
)
from playtester.containers.box import _open, address_port, look_at

PROBE = Path(__file__).with_name("container_probe.py")
REPO = Path(__file__).parents[2]


def _engines() -> list[str]:
    found = []
    for name in ("docker", "podman"):
        try:
            find_engine(name)
        except ContainerError:
            continue
        found.append(name)
    return found


ENGINES = _engines()
# On GitHub, Podman does without the two large images: they cost minutes and come from the same file.
LARGE = [name for name in ENGINES if name == "docker" or not os.environ.get("CI")]
in_containers = pytest.mark.parametrize(
    "isolation", ENGINES or [pytest.param("docker", marks=pytest.mark.skip(reason="needs Docker or Podman"))]
)
with_large_images = pytest.mark.parametrize(
    "isolation", LARGE or [pytest.param("docker", marks=pytest.mark.skip(reason="needs Docker"))]
)
everywhere = pytest.mark.parametrize("isolation", ["none", *ENGINES])
linux_only = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="looks at /proc")


@pytest.fixture
def game(tmp_path: Path) -> Path:
    folder = tmp_path / "game"
    folder.mkdir()
    (folder / "probe.py").write_bytes(PROBE.read_bytes())
    (folder / "probe.py").chmod(0o644)
    folder.chmod(0o755)
    return folder


def start(game: Path, isolation: str, *arguments: str, **more):
    more.setdefault("image", "base")
    more.setdefault("screen", "")
    return open_box([sys.executable, "probe.py", *arguments], folder=game, isolation=isolation, **more)


def listener() -> tuple[socket.socket, str]:
    server = socket.create_server(("127.0.0.1", 0))
    server.settimeout(60)
    return server, f"127.0.0.1:{server.getsockname()[1]}"


def printed(box, text: str, seconds: float = 30) -> str:
    end = time.monotonic() + seconds
    while text not in (log := box.log(500)):
        gone = box.exit_code is not None and time.monotonic() > end - seconds + 5
        assert time.monotonic() < end and not gone, f"{text!r} is not in {log!r}"
        time.sleep(0.05)
    return log


@everywhere
def test_a_game_connects_and_long_messages_come_through_whole(game, isolation) -> None:
    server, address = listener()
    with server, start(game, isolation, "echo", address=address) as box:
        connection, _ = server.accept()
        with connection, connection.makefile("rwb") as stream:
            for size in (1, 70_000, 20_000_000):
                message = os.urandom(size).replace(b"\n", b" ") + b"\n"
                stream.write(message)
                stream.flush()
                assert stream.readline() == message
            assert box.exit_code is None
        # The tester hung up, and the game notices.
        assert box.wait(20) == 0
        assert box.isolated == (isolation != "none")
        assert isolation in box.where or not box.isolated
    assert box not in _open


@everywhere
def test_a_game_may_connect_again(game, isolation) -> None:
    server, address = listener()
    with server, start(game, isolation, "twice", address=address) as box:
        for number in (b"1", b"2"):
            connection, _ = server.accept()
            with connection:
                assert connection.recv(1) == number
                connection.sendall(b"x")
        assert box.wait(20) == 0


@in_containers
def test_the_walls_of_a_container(game, isolation, tmp_path, monkeypatch) -> None:
    """Everything that `notice` promises."""
    monkeypatch.setenv("SOME_API_KEY", "do not show")
    private = tmp_path / "private.txt"
    private.write_text("mine")
    server, address = listener()
    other, _ = listener()
    with server, other:
        port = str(other.getsockname()[1])
        with start(game, isolation, "walls", port, str(private), address=address) as box:
            log = printed(box, "done")
            assert "ALLOWED" not in log
            assert log.count("refused") == 8
            assert "files of the person: False" in log
            assert "secret: None" in log
            assert "cannot reach the internet" in box.notice
    assert sorted(p.name for p in game.iterdir()) == ["probe.py"]


def test_without_a_container_the_notice_is_plain_and_keys_stay_out(game, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("SOME_API_KEY", "do not show")
    command = "import os; print('secret:', os.environ.get('SOME_API_KEY'), 'home:', 'HOME' in os.environ)"
    with open_box([sys.executable, "-c", command], folder=game, isolation="none", screen="") as box:
        assert box.wait(20) == 0
        assert "secret: None" in printed(box, "secret")
        assert not box.isolated
        assert "without a container" in box.notice


@in_containers
def test_a_writable_folder_is_a_copy(game, isolation) -> None:
    (game / ".git").mkdir()
    command = "echo changed >> probe.py; ls -a; echo ok"
    with open_box(
        ["sh", "-c", command], folder=game, isolation=isolation, image="base", writable=True
    ) as box:
        assert box.wait(30) == 0
        log = printed(box, "ok")
        assert "denied" not in log and ".git" not in log
    assert (game / "probe.py").read_bytes() == PROBE.read_bytes()


@in_containers
@pytest.mark.skipif(os.name == "nt", reason="Windows has no such marks")
def test_files_that_only_the_person_may_read_still_work(game, isolation) -> None:
    (game / "probe.py").chmod(0o600)
    with start(game, isolation, "display") as box:
        assert box.wait(30) == 0
        assert "DISPLAY none" in printed(box, "DISPLAY")


@in_containers
def test_too_much_memory_ends_the_game_and_says_so(game, isolation) -> None:
    with start(game, isolation, "memory", limits=Limits(memory="256m")) as box:
        assert box.wait(60) not in (None, 0)
        assert "256m" in box.reason


@in_containers
def test_a_flood_of_processes_stops_at_the_limit(game, isolation) -> None:
    with start(game, isolation, "many", limits=Limits(processes=64)) as box:
        log = printed(box, "processes:")
        assert int(log.split("processes:")[1].split()[0]) < 64


@everywhere
def test_the_time_limit(game, isolation) -> None:
    with start(game, isolation, "sleep", limits=Limits(seconds=3)) as box:
        assert box.wait(30) is not None
        assert "3 seconds" in box.reason


@everywhere
def test_a_long_log_keeps_its_end(game, isolation) -> None:
    with start(game, isolation, "loud") as box:
        assert box.wait(60) == 0
        assert printed(box, "the last line").splitlines()[-2:] == ["line 399999", "the last line"]
        assert len(box.log(10**9)) < 2 * 256 * 1024


@everywhere
@pytest.mark.skipif(os.name == "nt", reason="Windows has no signals")
def test_a_crash_has_its_code_and_last_words(game, isolation) -> None:
    with start(game, isolation, "crash") as box:
        assert box.wait(30) == -signal.SIGSEGV
        assert "about to crash" in printed(box, "crash")
        assert box.reason == ""


def _running(words: str) -> list[str]:
    listed = subprocess.run(["ps", "-ww", "-eo", "pid,args"], capture_output=True, text=True).stdout
    return [line for line in listed.splitlines() if words in line and "ps -ww" not in line]


@everywhere
@linux_only
def test_closing_ends_everything_that_the_game_started(game, isolation) -> None:
    mark = f"300.{uuid.uuid4().int % 10**9:09d}5"
    box = start(game, isolation, "child", mark)
    printed(box, "child started")
    end = time.monotonic() + 10
    while not _running(mark):
        assert time.monotonic() < end, "the child never ran"
        time.sleep(0.1)
    started = time.monotonic()
    threads = [threading.Thread(target=box.close) for _ in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert time.monotonic() - started < 10
    assert not _running(mark)
    assert box.exit_code is not None


@linux_only
def test_a_tester_that_is_killed_leaves_no_program_either(game) -> None:
    code = (
        "import sys, time; from playtester.containers import open_box\n"
        f"box = open_box(['sleep', '300.625'], folder={str(game)!r}, isolation='none', screen='')\n"
        "print('up', flush=True); time.sleep(300)"
    )
    process = subprocess.Popen([sys.executable, "-c", code], cwd=REPO, stdout=subprocess.PIPE, text=True)
    assert process.stdout.readline() == "up\n"
    assert _running("sleep 300.625")
    process.kill()
    process.communicate()
    end = time.monotonic() + 10
    while _running("sleep 300.625"):
        assert time.monotonic() < end, "the program still runs"
        time.sleep(0.1)


@in_containers
@linux_only
def test_a_tester_that_is_killed_leaves_no_container(game, isolation) -> None:
    """`kill -9` runs no clean-up code at all."""
    name = f"marker-{uuid.uuid4().hex}"
    code = (
        "import sys, time; from playtester.containers import open_box\n"
        f"box = open_box(['sleep', '300', '{name}'][:2], folder={str(game)!r}, isolation={isolation!r},"
        f" image='base', env={{'MARKER': {name!r}}})\n"
        "print(box._name, flush=True); time.sleep(300)"
    )
    process = subprocess.Popen([sys.executable, "-c", code], cwd=REPO, stdout=subprocess.PIPE, text=True)
    container = process.stdout.readline().strip()
    listing = [isolation, "ps", "-a", "--format", "{{.Names}}"]
    assert container and container in subprocess.run(listing, capture_output=True, text=True).stdout
    process.kill()
    process.wait()
    process.stdout.close()
    end = time.monotonic() + 15
    while container in subprocess.run(listing, capture_output=True, text=True).stdout:
        assert time.monotonic() < end, "the container is still there"
        time.sleep(0.2)


@in_containers
def test_a_port_leads_into_the_container(game, isolation) -> None:
    with start(game, isolation, "serve") as box:
        printed(box, "serving")
        for _ in range(3):
            with closing(socket.create_connection(("127.0.0.1", box.port(9222)), timeout=20)) as connection:
                assert connection.recv(100) == b"from inside"


@everywhere
def test_a_program_that_cannot_start_says_what_to_do(game, isolation) -> None:
    with pytest.raises(ProgramNotStartedError) as missing:
        open_box(["./not-there"], folder=game, isolation=isolation, image="base", screen="")
    assert "command" in missing.value.fix
    if os.name != "nt":
        (game / "game.sh").write_text("#!/bin/sh\necho hi\n")
        with pytest.raises(ProgramNotStartedError) as closed:
            open_box(["game.sh"], folder=game, isolation=isolation, image="base", screen="")
        assert "chmod +x" in closed.value.fix


@in_containers
def test_a_program_for_windows_is_refused_with_the_way_out(game, isolation) -> None:
    (game / "Game.exe").write_bytes(b"MZ" + bytes(100))
    with pytest.raises(ProgramNotStartedError) as wrong:
        open_box(["Game.exe"], folder=game, isolation=isolation)
    assert "Windows" in wrong.value.message and "Linux" in wrong.value.fix


def test_the_machine_that_a_program_was_built_for(tmp_path) -> None:
    program = tmp_path / "game"
    for number, name in ((62, "amd64"), (183, "arm64")):
        program.write_bytes(b"\x7fELF" + bytes(14) + number.to_bytes(2, "little"))
        assert look_at(program) == name
    program.write_text("#!/bin/sh\n")
    assert look_at(program) == ""


@in_containers
def test_an_image_without_python_says_so(game, isolation) -> None:
    with pytest.raises(ContainerError) as wrong:
        open_box(["true"], folder=game, isolation=isolation, image="docker.io/library/ubuntu:24.04")
    assert "install python3" in wrong.value.fix


@in_containers
def test_more_files_can_be_shown(game, isolation, tmp_path) -> None:
    tool = tmp_path / "engine" / "tool.sh"
    tool.parent.mkdir()
    tool.write_text('#!/bin/sh\necho "the tool runs in $PWD with $1"\n')
    tool.chmod(0o755)
    command = [str(tool), str(game / "probe.py")]
    with open_box(command, folder=game, isolation=isolation, image="base") as box:
        assert box.wait(30) == 0
        assert "the tool runs in /game with /game/probe.py" in printed(box, "runs")
    # The same through a variable, and with a folder that is not a program.
    (tool.parent / "data.txt").write_text("some data")
    command = ["sh", "-c", '"$TOOL" you; cat "$1/data.txt"', "sh", str(tool.parent)]
    more = {"env": {"TOOL": str(tool)}, "mounts": [tool.parent]}
    with open_box(command, folder=game, isolation=isolation, image="base", **more) as box:
        assert box.wait(30) == 0
        assert "with you" in printed(box, "some data")


@with_large_images
def test_the_screen_image_gives_a_screen(game, isolation) -> None:
    with start(game, isolation, "display", image="screen", screen="640x480") as box:
        assert box.wait(30) == 0
        assert "DISPLAY :" in printed(box, "DISPLAY")


def test_godot_is_checked_before_it_is_used(tmp_path) -> None:
    """The script that the image `godot:<version>` runs, with a release in a folder."""
    release = tmp_path / "4.9-stable"
    release.mkdir()
    kind = "arm64" if platform.machine() == "aarch64" else "x86_64"
    name = f"Godot_v4.9-stable_linux.{kind}"
    with zipfile.ZipFile(release / f"{name}.zip", "w") as archive:
        archive.writestr(name, "the engine")
    right = hashlib.sha512((release / f"{name}.zip").read_bytes()).hexdigest()
    script = REPO / "playtester/containers/images/fetch_godot.py"
    for sums, code in ((right, 0), ("0" * 128, 1)):
        (release / "SHA512-SUMS.txt").write_text(f"{sums}  {name}.zip\n")
        target = tmp_path / f"godot-{code}"
        run = (
            f"import runpy; main = runpy.run_path({str(script)!r})['main']\n"
            f"main.__globals__['TARGET'] = {str(target)!r}; main('4.9')"
        )
        env = {**os.environ, "GODOT_RELEASES": tmp_path.as_uri()}
        assert subprocess.run([sys.executable, "-c", run], env=env, capture_output=True).returncode == code
        assert target.exists() == (code == 0)


def test_an_address_is_read_in_both_forms() -> None:
    assert address_port("127.0.0.1:41873") == address_port("ws://127.0.0.1:41873/token") == 41873
    with pytest.raises(ContainerError):
        address_port("nonsense")


@everywhere
def test_a_workspace_is_a_copy_with_a_shell(game, isolation, tmp_path) -> None:
    with open_workspace(game, isolation=isolation) as space:
        assert space.bash("echo new > made.txt; ls; exit 3") == (3, "made.txt\nprobe.py\n")
        assert space.read("made.txt") == b"new\n"
        assert space.read("made.txt", 2) == b"ne"
        code, text = space.bash("sleep 30", 1)
        assert code == 124
        code, text = space.bash("yes 0123456789 | head -c 3000000")
        assert code == 0 and "characters cut" in text and len(text) < 20_000
        assert space.bash("echo a\0b")[0] == 2
        with pytest.raises(FileNotFoundError):
            space.read("/dev/zero")
        space.copy_in(PROBE, "deep.py")
        assert space.bash("wc -c < deep.py")[1].strip() == str(PROBE.stat().st_size)
        assert space.copy_out("made.txt", tmp_path / "out.txt")
        assert not space.copy_out("missing", tmp_path / "nothing")
        assert not (tmp_path / "nothing").exists()
    assert (tmp_path / "out.txt").read_text() == "new\n"
    assert not (game / "made.txt").exists()


@everywhere
@pytest.mark.skipif(os.name == "nt", reason="links need rights on Windows")
def test_no_link_or_pipe_comes_out_of_a_workspace(game, isolation, tmp_path) -> None:
    with open_workspace(isolation=isolation) as space:
        space.bash("mkdir -p out/deep; echo a > out/deep/a; ln -s /etc/passwd out/link; mkfifo out/pipe")
        space.bash("ln -s /etc folder")
        assert space.copy_out("out", tmp_path / "out")
        assert not space.copy_out("folder", tmp_path / "folder")
        assert not space.copy_out("out/link", tmp_path / "link")
    assert [p.name for p in (tmp_path / "out").rglob("*")] == ["deep", "a"]


@in_containers
def test_a_giant_file_does_not_fill_this_machine(isolation, tmp_path) -> None:
    from playtester.containers.files import TooMuchError

    with open_workspace(isolation=isolation) as space:
        space.bash("truncate -s 500G big")
        with pytest.raises(TooMuchError):
            space.copy_out("big", tmp_path / "big", most_bytes=1000)
    assert not (tmp_path / "big").exists()


@everywhere
def test_the_grader_sees_only_what_was_handed_in(game, isolation, tmp_path) -> None:
    (tmp_path / "handed").mkdir()
    (tmp_path / "handed" / "answer.txt").write_text("42")
    judge = tmp_path / "judge"
    judge.mkdir()
    (judge / "judge.sh").write_text(
        'test "$(cat "$PLAYTESTER_SUBMISSION/answer.txt")" = "$RIGHT" || exit 1\n'
        'echo yes > "$PLAYTESTER_VERDICT/result"\n'
    )
    code, text = grade(
        ["bash", "judge.sh"], tmp_path / "handed", tmp_path / "verdict", folder=judge, env={"RIGHT": "42"},
        isolation=isolation,
    )  # fmt: skip
    assert (code, text) == (0, "")
    assert (tmp_path / "verdict" / "result").read_text() == "yes\n"


@in_containers
def test_nothing_is_left_behind(isolation) -> None:
    """Runs after the others in a plain run, and is still true when it does not."""
    listing = [isolation, "ps", "-a", "--filter", "status=exited", "--filter", "label=playtester=box", "-q"]
    end = time.monotonic() + 10
    while subprocess.run(listing, capture_output=True, text=True).stdout.strip():
        assert time.monotonic() < end
        time.sleep(0.5)


@with_large_images
def test_the_browser_image_draws_a_page_of_the_game(game, isolation) -> None:
    (game / "index.html").write_text(
        "<title>no</title><canvas id=c></canvas><script>"
        "const g = c.getContext('webgl'); document.title = g.getParameter(g.VERSION)</script>"
    )
    command = ["chromium", "--remote-debugging-port=9222", "file:///game/index.html"]
    with open_box(command, folder=game, isolation=isolation, image="browser") as box:
        address = f"http://127.0.0.1:{box.port(9222)}/json"
        title, end = "", time.monotonic() + 40
        while "WebGL" not in title:
            assert time.monotonic() < end, f"{title!r}; {box.log()}"
            time.sleep(0.2)
            with contextlib.suppress(OSError, IndexError, http.client.HTTPException):
                title = json.load(urllib.request.urlopen(address, timeout=5))[0]["title"]
        assert "WebGL 1.0" in title


@in_containers
@pytest.mark.parametrize(
    ("command", "advice"),
    [
        ("echo x > made.txt", "writable = true"),
        ("echo 'Failed to resolve libhostfxr.so'; exit 1", "dotnet publish"),
        ("echo 'x: error while loading shared libraries: libx.so.1'; exit 127", "packages"),
    ],
)
def test_the_usual_failures_come_with_advice(game, isolation, command, advice) -> None:
    with open_box(["sh", "-c", command], folder=game, isolation=isolation, image="base", screen="") as box:
        assert box.wait(30) != 0
        assert advice in box.hint


@in_containers
def test_two_programs_build_an_image_only_once(isolation) -> None:
    code = (
        "import sys; from playtester.containers import ensure_image, find_engine, images\n"
        f"engine = find_engine({isolation!r}); base = ensure_image(engine, 'base')\n"
        "print(images._on_top(engine, base, 'test', 'RUN sleep 1; echo ' + sys.argv[1], '', print, 'BUILDS'))"
    )
    command = [sys.executable, "-c", code, uuid.uuid4().hex]
    two = [subprocess.Popen(command, cwd=REPO, stdout=subprocess.PIPE, text=True) for _ in range(2)]
    said = [one.communicate(timeout=120)[0] for one in two]
    assert [one.returncode for one in two] == [0, 0]
    assert sum("BUILDS" in text for text in said) == 1
    name = said[0].split()[-1]
    assert name == said[1].split()[-1]
    subprocess.run([isolation, "image", "rm", "-f", name], capture_output=True)


@in_containers
@pytest.mark.parametrize("how", ["server", "connection"])
def test_a_port_that_is_taken_in_the_container_stops_nobody(game, isolation, how) -> None:
    """Players share the loopback of their server, where a program may use the number that was free here."""
    server, address = listener()
    port = address.rsplit(":", 1)[1]
    page = f"http://localhost/?playtester=ws://{address}/token"
    with server, start(game, isolation, "hold", port, how) as other:
        printed(other, "held")
        with start(game, isolation, "told", page, address=address, beside=other) as box:
            connection, _ = server.accept()
            with connection, connection.makefile("rwb") as stream:
                stream.write(b"hello\n")
                stream.flush()
                assert stream.readline() == b"hello\n"
            _, told_page, told_address = printed(box, "told").split()[:3]
        assert told_address != address
        assert told_page == page.replace(address, told_address)
