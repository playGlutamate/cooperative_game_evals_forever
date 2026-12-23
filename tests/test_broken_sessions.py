"""When the harness fails, the run ends and is not scored. A model's own mistakes never end it."""

import asyncio
import sys
import time

import pytest

from core import containers
from core.containers import InfraError, Session
from core.runner import Arena, model_contestant
from interfaces import ToolCall

ECHO = """
import json, sys, time
for line in sys.stdin:
    request = json.loads(line)
    if request["op"] == "export":
        print(json.dumps({"exported": True}), flush=True)
    elif request["arguments"].get("crash"):
        sys.exit("the game fell over")
    else:
        print(end=request["arguments"].get("noise", ""))
        time.sleep(request["arguments"].get("sleep", 0))
        print(json.dumps({"content": []}), flush=True)
"""


def with_session(scenario):
    """A session that runs in a plain process, so these tests need no Docker."""

    async def run():
        session = Session("unused")
        session._process = await asyncio.create_subprocess_exec(
            sys.executable, "-c", ECHO, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )  # fmt: skip
        try:
            async with asyncio.timeout(20):
                return await scenario(session)
        finally:
            if session._process.returncode is None:
                session._process.kill()
            await session._process.wait()

    return asyncio.run(run())


@pytest.mark.parametrize(
    ("arguments", "reason"),
    [
        ({"crash": True}, "the game fell over"),
        ({"noise": "debug: "}, "not JSON"),
        ({"sleep": 5}, "did not answer"),
    ],
)
def test_a_broken_session_is_an_infra_error(monkeypatch, arguments, reason):
    monkeypatch.setattr(containers, "SESSION_TIMEOUT", 1.0)
    with pytest.raises(InfraError, match=reason):
        with_session(lambda session: session.call(ToolCall("move", arguments)))


def test_arguments_that_are_not_json_do_not_break_the_session():
    async def scenario(session):
        with pytest.raises(ValueError, match="JSON"):
            await session.call(ToolCall("move", {"x": float("nan")}))
        return await session.export()

    assert with_session(scenario) == {"exported": True}


def test_running_out_of_time_in_a_call_does_not_spoil_the_export():
    async def scenario(session):
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.3):
                await session.call(ToolCall("move", {"sleep": 1}))
        return await session.export()

    assert with_session(scenario) == {"exported": True}


async def leave(player):
    pass


def play(repo, monkeypatch, handler):
    """One attempt by a model that, like the real SDK, turns every failed call into a message and goes on."""
    agent = pytest.importorskip("core.agent")
    heard = []

    async def stubborn(run, *, handler, **options):
        for _ in range(2):
            try:
                await handler("move", {})
            except (InfraError, ValueError) as error:
                heard.append(str(error))

    monkeypatch.setattr(agent, "run_agent", stubborn)
    contestant = model_contestant(repo.task.lineup(["a"]))
    return heard, lambda: asyncio.run(contestant(repo.task, Arena([], handler, leave, None)))


def test_a_harness_failure_in_a_tool_call_ends_the_run(repo, monkeypatch):
    async def handler(player, tool, arguments):
        raise InfraError("session exited")

    _, attempt = play(repo, monkeypatch, handler)
    started = time.monotonic()
    with pytest.raises(InfraError, match=r"^session exited$"):
        attempt()
    assert time.monotonic() - started < 5


def test_a_models_own_mistake_does_not_end_the_run(repo, monkeypatch):
    async def handler(player, tool, arguments):
        raise ValueError("no such move")

    heard, attempt = play(repo, monkeypatch, handler)
    assert attempt().status == "completed"
    assert heard == ["no such move", "no such move"]
