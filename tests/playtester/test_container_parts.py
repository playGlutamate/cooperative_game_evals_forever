"""The parts that both games and tasks run with: output that has an end, files that are only files, and one
line of JSON for another. None of this needs Docker."""

import asyncio
import io
import os
import subprocess
import sys
import tarfile
import time

import pytest

from playtester.containers import ContainerError, workspace
from playtester.containers.engine import Engine, Output, run_bounded
from playtester.containers.files import TooMuchError, copy_out, keep_plain_files, unpack
from playtester.containers.lines import LineSession
from playtester.containers.workspace import OUTPUT_LIMIT, ContainerShell
from playtester.errors import InfraError


def test_only_plain_files_and_folders_are_left(tmp_path):
    secret = tmp_path / "reference.txt"
    secret.write_text("the answer", encoding="utf-8")
    root = tmp_path / "submission"
    closed = root / "src" / "closed"
    closed.mkdir(parents=True)
    (root / "kept.txt").write_text("mine", encoding="utf-8")
    (root / "answer.txt").symlink_to(secret)
    (root / "folder").symlink_to(tmp_path)
    (closed / "answer.txt").symlink_to(secret)
    if hasattr(os, "mkfifo"):  # Windows has no such pipes
        os.mkfifo(root / "pipe")
    closed.chmod(0)
    assert keep_plain_files(root)
    left = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    assert left == ["kept.txt", "src", "src/closed"]
    assert secret.read_text(encoding="utf-8") == "the answer"


def test_a_link_in_place_of_the_file_counts_as_missing(tmp_path):
    link = tmp_path / "answer.txt"
    link.symlink_to("/app/reference.txt")
    assert not keep_plain_files(link)
    assert not link.is_symlink()


def test_very_deep_folders_do_not_stop_the_cleaning(tmp_path):
    root = tmp_path / "submission"
    here = root
    here.mkdir()
    # Deeper than Python can recurse, unless the system does not allow such a long path, as macOS.
    longest = os.pathconf("/", "PC_PATH_MAX") if hasattr(os, "pathconf") else 32_000
    for _ in range(min(1200, (longest - len(str(root)) - len("/link/")) // 2)):
        here = here / "a"
        here.mkdir()
    (here / "link").symlink_to("/etc/passwd")
    try:
        assert keep_plain_files(root)
        assert not (here / "link").is_symlink()
    finally:
        subprocess.run(["rm", "-rf", root], check=True)


def python(code):
    return [sys.executable, "-c", code]


def test_ordinary_output_is_kept_whole():
    code = "import sys; sys.stdout.buffer.write(b'out'); sys.stderr.buffer.write(b'err'); sys.exit(3)"
    assert run_bounded(python(code), 20, 100) == Output(3, b"out", b"err", 0)


def test_a_flood_keeps_only_its_two_ends():
    code = "import sys; w = sys.stdout.write; w('start'); [w('x' * 1000) for _ in range(5000)]; w('the end')"
    done = run_bounded(python(code), 20, 1000)
    assert len(done.stdout) == 2000
    assert done.stdout.startswith(b"startx")
    assert done.stdout.endswith(b"xthe end")
    assert done.dropped == 5 + 5_000_000 + 7 - 2000


def test_a_program_that_never_ends_is_stopped():
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        run_bounded(python("while True: print('x' * 1000)"), 1, 1000)
    assert time.monotonic() - started < 10


def test_a_child_that_keeps_the_output_open_does_not_outlast_the_limit():
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        run_bounded(["sh", "-c", "sleep 8 & echo hi"], 0.5, 1000)
    assert time.monotonic() - started < 5


def test_the_agent_is_told_how_much_was_cut(monkeypatch):
    done = Output(0, b"a" * 20_000, b"z" * 20_000, dropped=1_000_000)
    monkeypatch.setattr(workspace, "run_bounded", lambda *arguments: done)
    _, text = ContainerShell(Engine("docker"), "unused", "/workspace", owner=0).bash("noise")
    assert text.startswith("aaa") and text.endswith("zzz")
    assert f"[{1_040_000 - OUTPUT_LIMIT} characters cut]" in text


def test_trouble_with_containers_is_nobodys_loss():
    assert issubclass(ContainerError, InfraError)


def tar(*members):
    """A tar stream with these (name, type, content or the name that a link leads to, mode)."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as archive:
        for name, kind, content, mode in members:
            entry = tarfile.TarInfo(name)
            entry.type, entry.mode = kind, mode
            if kind == tarfile.REGTYPE:
                entry.size = len(content)
                archive.addfile(entry, io.BytesIO(content))
            else:
                entry.linkname = content
                archive.addfile(entry)
    out.seek(0)
    return out


FILE, FOLDER, LINK, HARD = tarfile.REGTYPE, tarfile.DIRTYPE, tarfile.SYMTYPE, tarfile.LNKTYPE


def test_a_stream_cannot_lead_out_of_its_folder(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("mine")
    stream = tar(
        ("x", FOLDER, "", 0),
        ("x/../../out.txt", FILE, b"1", 0o644),
        ("/abs.txt", FILE, b"1", 0o644),
        ("x/link", LINK, str(tmp_path), 0o777),
        ("x/hard", HARD, "../secret.txt", 0o644),
        ("x/hard2", HARD, str(secret), 0o644),
        ("x/open", FILE, b"yes", 0o666),
        ("x/shut", FILE, b"yes", 0),
        ("x/again", HARD, "x/open", 0o666),
    )
    assert unpack(stream, tmp_path / "in" / "got", most_bytes=1000)
    assert sorted(p.name for p in (tmp_path / "in" / "got").iterdir()) == ["again", "open", "shut"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["in", "secret.txt"]
    assert (tmp_path / "in" / "got" / "again").read_bytes() == b"yes"


def test_a_stream_through_a_link_writes_into_no_other_folder(tmp_path):
    """First a link, then a file `in` it: the file lands in a real folder of that name."""
    stream = tar(("x", FOLDER, "", 0o755), ("x/a", LINK, str(tmp_path), 0o777), ("x/a/b", FILE, b"1", 0o644))
    assert unpack(stream, tmp_path / "got", most_bytes=1000)
    assert not (tmp_path / "got" / "a").is_symlink()
    assert not (tmp_path / "b").exists()


def test_second_names_of_a_file_take_no_room_but_are_counted(tmp_path):
    many = [(f"x/{n}", HARD, "x/first", 0o644) for n in range(50)]
    members = [("x/first", FILE, b"0" * 900, 0o644), *many]
    assert unpack(tar(*members), tmp_path / "got", most_bytes=1000)
    assert {p.stat().st_ino for p in (tmp_path / "got").iterdir()} == {(tmp_path / "got/first").stat().st_ino}
    with pytest.raises(TooMuchError):
        unpack(tar(*members), tmp_path / "again", most_bytes=1000, most_files=50)


@pytest.mark.parametrize("ending", ["sys.exit(1)", "sys.exit(0)"])
def test_a_copy_that_fails_leaves_nothing_behind(tmp_path, ending):
    """The agent stopped the container during the copy: the stream is cut, or the command failed."""
    whole = tar(("x", FOLDER, "", 0o755), ("x/half", FILE, b"0" * 100_000, 0o644)).getvalue()
    (tmp_path / "stream").write_bytes(whole if ending == "sys.exit(1)" else whole[:50_000])
    code = f"import sys; sys.stdout.buffer.write(open({str(tmp_path / 'stream')!r}, 'rb').read()); "
    code += f"sys.stdout.flush(); {ending}"
    assert not copy_out(python(code), tmp_path / "answer", most_bytes=10**6, seconds=20)
    assert not (tmp_path / "answer").exists()


def test_a_failed_copy_never_removes_what_was_there(tmp_path):
    (tmp_path / "mine.txt").write_text("keep me")
    assert not copy_out(python("import sys; sys.exit(1)"), tmp_path, most_bytes=10**6, seconds=20)
    assert (tmp_path / "mine.txt").exists()


ECHO = """
import json, sys, time
for line in sys.stdin.buffer:  # as bytes, since Windows would not read them as UTF-8
    request = json.loads(line)
    if request.get("crash"):
        sys.exit("the game fell over")
    print(end=request.get("noise", ""))
    time.sleep(request.get("sleep", 0))
    print(json.dumps({"heard": request}), flush=True)
"""


def with_session(scenario, seconds=60):
    async def run():
        def end():
            if session._process.returncode is None:
                session._process.kill()

        session = LineSession(python(ECHO), end=end, seconds=seconds)
        async with asyncio.timeout(20), session:
            return await scenario(session)

    return asyncio.run(run())


@pytest.mark.parametrize(
    ("message", "reason"),
    [
        ({"crash": True}, "the game fell over"),
        ({"noise": "debug: "}, "not JSON"),
        ({"sleep": 5}, "did not answer"),
    ],
)
def test_a_broken_session_is_an_infra_error(message, reason):
    with pytest.raises(InfraError, match=reason):
        with_session(lambda session: session.request(message), seconds=1.0)


def test_arguments_that_are_not_json_do_not_break_the_session():
    async def scenario(session):
        with pytest.raises(ValueError, match="JSON"):
            await session.request({"x": float("nan")})
        return await session.request({"é": 1})

    assert with_session(scenario) == {"heard": {"é": 1}}


def test_running_out_of_time_in_a_call_does_not_spoil_the_next():
    async def scenario(session):
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.3):
                await session.request({"sleep": 1})
        return await session.request({"last": True})

    assert with_session(scenario) == {"heard": {"last": True}}
