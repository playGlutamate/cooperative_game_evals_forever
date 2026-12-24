"""The exact commands that a task gives to Docker: its limits, its shell and its grader.

Posted results can only be compared while these stay as they are. A program that only writes down what it is
told stands in for Docker, so this holds whatever our code looks like inside.
"""

import asyncio
import json
import os
import re
import sys
import tarfile

import pytest

from core import containers
from core.runner import workspace_tool
from core.tasks import REPO, find_task
from interfaces import ToolCall
from interfaces.serialization import canonical_json
from playtester.containers import files
from playtester.containers.lines import LineSession

FAKE = """#!{python}
import json, os, sys
told = sys.argv[1:]
with open({log!r}, "a") as log:
    log.write(json.dumps([told, os.environ.get("BUILDX_NO_DEFAULT_ATTESTATIONS")]) + "\\n")
if told[0] == "run" and "-i" in told:
    for line in sys.stdin:
        print(json.dumps({{"content": [], "tools": [], "heard": json.loads(line)}}), flush=True)
        if json.loads(line)["op"] == "export":
            break  # the real one is ended by `docker rm`
elif told[0] == "exec":
    print("said", end="")
"""
CAPS = ["--network", "none", "--memory", "768m", "--cpus", "1", "--pids-limit", "256", "--label", "cge=1"]


@pytest.fixture
def told(tmp_path, monkeypatch):
    """What Docker was told so far, with the random part of each name taken out."""
    if os.name == "nt":
        pytest.skip("Windows does not start a script by its first line")
    log, fake = tmp_path / "log", tmp_path / "bin" / "docker"
    fake.parent.mkdir()
    fake.write_text(FAKE.format(python=sys.executable, log=str(log)), encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake.parent}{os.pathsep}{os.environ['PATH']}")

    def read():
        lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        return [[re.sub(r"-[0-9a-f]{10}\b", "-*", word) for word in words] for words, _ in lines]

    read.log = log
    return read


def test_a_session(told):
    async def play():
        async with containers.Session("image") as session:
            await session.call(ToolCall("move", {"to": "b"}, 1))
            await session.leave(1)
            return await session.export()

    assert asyncio.run(play())["heard"] == {"op": "export"}
    name = "cge-session-*"
    assert told() == [
        ["run", "-i", "--rm", "--read-only", "--name", name, *CAPS, "image"],
        ["rm", "-f", name],
    ]


def test_a_workspace(told):
    name = "cge-workspace-*"
    with containers.Workspace("image", "/app") as workspace:
        assert workspace.bash("ls -a", 7) == (0, "said")
        assert workspace.bash("ls") == (0, "said")
        assert workspace.read("/a.png", 100) == b"said"
        assert workspace_tool(workspace, "bash", {"command": "ls", "timeout_sec": 9999}).to_json()
    script = 'test -f "$1" && exec timeout 20 head -c "$2" -- "$1"'
    assert told() == [
        ["run", "-d", "--rm", "--init", "--name", name, *CAPS, "-w", "/app", "image", "sleep", "infinity"],
        ["exec", name, "timeout", "-k", "5", "7", "bash", "-lc", "ls -a"],
        ["exec", name, "timeout", "-k", "5", "120", "bash", "-lc", "ls"],
        ["exec", name, "sh", "-c", script, "read", "/a.png", "100"],
        ["exec", name, "timeout", "-k", "5", "600", "bash", "-lc", "ls"],
        ["rm", "-f", name],
    ]


def test_the_grader(told, tmp_path):
    submission, output = tmp_path / "submission", tmp_path / "verdict"
    containers.verify("image", submission, output, 60)
    name = "cge-verifier-*"
    assert told() == [
        ["run", "--name", name, *CAPS, "-v", f"{submission}:/submission:ro", "-v", "/verdict", "image"],
        ["cp", f"{name}:/verdict/.", str(output)],
        ["rm", "-f", "-v", name],
    ]


def test_a_build(told):
    task = find_task("basic_play_test")
    assert containers.build(task, "session") == f"cge/{task.id}:session".lower()
    dockerfile = str(task.directory / "session" / "Dockerfile")
    assert told() == [
        ["build", "-q", "-t", f"cge/{task.id}:session".lower(), "-f", dockerfile, str(REPO)],
    ]
    assert json.loads(told.log.read_text(encoding="utf-8"))[1] == "1"


def test_a_task_may_hand_in_any_number_of_files(told, tmp_path):
    """A playtest's workspace has a limit, which a task never had."""
    names = [f"out/{number}" for number in range(files.MOST_FILES + 1)]
    with tarfile.open(tmp_path / "work.tar", "w") as archive:
        for name in names:
            archive.addfile(tarfile.TarInfo(name))
    # `test -L` says that it is no link, and the question whether it can be collected is answered with yes.
    script = f"#!/bin/sh\ncase $1 in cp) cat '{tmp_path / 'work.tar'}';; exec) test $3 != test;; esac\n"
    (tmp_path / "bin" / "docker").write_text(script, encoding="utf-8")
    assert containers.Workspace("image", "/app").copy_out("/app/out", tmp_path / "out")
    assert len(list((tmp_path / "out").iterdir())) == len(names)


def test_a_session_speaks_the_same_json_as_our_records():
    """The engine writes its lines itself, since it cannot import `interfaces`."""
    message = {"b": [1, 2.5, None], "a": {"é": "x\n\u2028"}}

    class Pipe:
        said = b""

    async def exchange(line):
        Pipe.said = line
        return {}

    session = LineSession([], end=lambda: None)
    session._exchange = exchange
    asyncio.run(session.request(message))
    assert Pipe.said == canonical_json(message).encode() + b"\n"
