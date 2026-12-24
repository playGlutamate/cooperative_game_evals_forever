"""An outside agent over MCP, played by a scripted MCP client. No real agent or model is involved."""

import asyncio
import dataclasses
import http.client
import json
import os
import re
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import pytest

from core import outside, rollouts
from core.errors import InfraError, UsageError
from core.models import is_isolated, outside_seat
from core.runner import Arena, record_rollout
from core.tasks import REPO, find_task
from interfaces import ImageContent, TextContent, ToolResult, ToolSpec
from tests.conftest import hand_in, make_record, write_json
from tests.test_openai_agent import needs_docker

mcp = pytest.importorskip("mcp")
ADD = ToolSpec(
    "add",
    "Add.",
    {"type": "object", "properties": {"by": {"type": "integer"}}, "required": ["by"]},
)


class Visitor:
    """Reads the address that `join` prints, connects to it and follows a script."""

    def __init__(self, monkeypatch, script):
        self.results = []
        self.task = None
        welcome = outside.welcome

        def announce(task, address):
            self.address = address
            self.task = asyncio.get_running_loop().create_task(self.visit(script))
            return welcome(task, address)

        monkeypatch.setattr(outside, "welcome", announce)

    async def visit(self, script):
        async with mcp.Client(self.address) as client:
            self.offered = [t.name for t in (await client.list_tools()).tools]
            for tool, arguments in script:
                self.results.append(await client.call_tool(tool, arguments))

    def texts(self):
        return [r.content[0].text for r in self.results]


def play(task, handler):
    async def leave(player):
        pass

    async def scenario():
        async with asyncio.timeout(20):
            return await outside.outside_contestant(0)(task, Arena([ADD], handler, leave, None))

    return asyncio.run(scenario())


def test_an_agent_connects_plays_and_finishes(repo, monkeypatch):
    reached = []

    async def handler(player, tool, arguments):
        reached.append((player, tool, arguments))
        return ToolResult((TextContent("added"), ImageContent("aGk=")))

    visitor = Visitor(
        monkeypatch,
        [
            ("add", {"by": 1}),
            ("read_task", {}),
            ("add", {}),
            ("add", {"by": 2}),
            ("finish", {"message": "Bye"}),
        ],
    )
    attempt = play(repo.task, handler)
    assert visitor.offered == ["read_task", "add", "finish"]
    assert reached == [(0, "add", {"by": 2})]
    early, told, malformed, added, end = visitor.results
    assert early.is_error and "read_task first" in early.content[0].text
    assert told.content[0].text == "You are player 1."
    assert malformed.is_error and "`by` is missing" in malformed.content[0].text
    assert added.content[1].data == "aGk="
    assert "being graded" in end.content[0].text
    assert (attempt.status, attempt.final_messages, attempt.usage) == ("completed", ("Bye",), ())
    assert [e["role"] for e in attempt.transcripts[0]] == ["user", "assistant", "tool", "assistant"]
    assert 0 <= attempt.seconds < 20


def test_the_time_limit_starts_with_the_first_call_and_ends_the_attempt(repo, monkeypatch):
    Visitor(monkeypatch, [("read_task", {})])
    task = dataclasses.replace(repo.task, agent_timeout_sec=0.2)
    assert play(task, None).status == "timeout"


def test_a_broken_game_is_never_scored(repo, monkeypatch):
    async def handler(player, tool, arguments):
        raise InfraError("session exited")

    visitor = Visitor(monkeypatch, [("read_task", {}), ("add", {"by": 1})])
    with pytest.raises(InfraError, match="session exited"):
        play(repo.task, handler)
    assert visitor.results[-1].is_error


def test_the_address_is_secret_and_local(repo):
    async def scenario():
        desk = outside.Desk(repo.task, Arena([ADD], None, None, None))
        async with outside.serving(desk, 0) as first, outside.serving(desk, 0) as second:
            return first, second

    first, second = asyncio.run(scenario())
    assert first.startswith("http://127.0.0.1:")
    assert first.split("/")[3] != second.split("/")[3] and len(first.split("/")[3]) >= 20


def test_the_page_about_agents_agrees_with_what_join_prints(repo):
    page = (REPO / "docs" / "your-agent.md").read_text("utf-8")
    commands = [
        line.strip() for line in outside.welcome(repo.task, "ADDRESS").splitlines() if "mcp add" in line
    ]
    assert len(commands) == 2 and all(f"\n{command}\n" in page for command in commands)
    settings = re.findall(r"^```json\n(.*?)^```", page, re.MULTILINE | re.DOTALL)
    assert len(settings) == 4
    for text in settings:
        [servers] = [value for value in json.loads(text).values() if isinstance(value, dict)]
        assert servers["game"]["url"] == "ADDRESS"


def test_the_tools_say_that_they_are_harmless(repo):
    """Or Codex asks before every call, and refuses all of them when nobody is there to answer."""

    async def scenario():
        desk = outside.Desk(repo.task, Arena([ADD], None, None, None))
        async with outside.serving(desk, 0) as address, mcp.Client(address) as client:
            return (await client.list_tools()).tools

    hints = [tool.annotations for tool in asyncio.run(scenario())]
    assert len(hints) == 3
    assert all(h.destructive_hint is False and h.open_world_hint is False for h in hints)


def open_stream(address):
    """Join the server and leave the stream for its news open, as Kimi Code does."""
    host, path = address.removeprefix("http://").split("/", 1)
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    hello = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}
    first = http.client.HTTPConnection(host, timeout=10)
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": hello})
    first.request("POST", f"/{path}", body, headers)
    answer = first.getresponse()
    answer.read()
    first.close()
    headers["Mcp-Session-Id"] = answer.headers["Mcp-Session-Id"]
    stream = http.client.HTTPConnection(host, timeout=10)
    stream.request("GET", f"/{path}", headers=headers)
    assert stream.getresponse().status == 200
    return stream


def test_an_agent_that_stays_connected_causes_no_error_text(repo, capfd):
    async def scenario():
        desk = outside.Desk(repo.task, Arena([ADD], None, None, None))
        async with outside.serving(desk, 0) as address:
            stream = await asyncio.to_thread(open_stream, address)
        stream.close()

    asyncio.run(scenario())
    assert capfd.readouterr().err == ""


def test_a_taken_port_is_explained(repo):
    async def scenario():
        desk = outside.Desk(repo.task, Arena([ADD], None, None, None))
        async with outside.serving(desk, 0) as address:
            taken = int(address.split(":")[2].split("/")[0])
            async with outside.serving(desk, taken):
                pass

    with pytest.raises(UsageError, match="Try another with --port"):
        asyncio.run(scenario())


def test_calls_after_the_end_change_nothing(repo):
    async def scenario():
        desk = outside.Desk(repo.task, Arena([ADD], None, None, None))
        await desk.call("read_task", {})
        await desk.call("finish", {})
        return await desk.call("add", {"by": 1})

    assert asyncio.run(scenario()).is_error


def test_outside_results_never_share_a_table_with_isolated_ones(repo):
    seat = outside_seat("codex", "claude-test-1")
    assert not is_isolated(seat.harness) and not is_isolated(f"claude-agent-sdk+{seat.harness}")
    before = rollouts.load_catalog()
    assert before.outside() == ""
    folder = repo.rollout.parent / "outside-run"
    folder.mkdir()
    record = make_record(
        repo.task, run_id="outside-run", players=(seat,), harness=seat.harness, has_replay=False, agents=()
    )
    write_json(folder / "rollout.json", record)
    hand_in(folder)
    assert all(c.passed for _, checks in rollouts.validate() for c in checks)
    after = rollouts.load_catalog()
    assert after.leaderboard() == before.leaderboard()
    assert "| claude-test-1 | outside-codex | - | 1/1 | 1/1 |" in after.outside()
    hidden = dataclasses.replace(record, harness="claude-agent-sdk")
    write_json(folder / "rollout.json", hidden)
    failed = [c.name for _, checks in rollouts.validate() for c in checks if not c.passed]
    assert failed == ["harness is named"]


@needs_docker
def test_a_scripted_agent_wins_in_the_real_containers(monkeypatch, tmp_path):
    task = find_task("basic_play_test")
    solution = json.loads((task.directory / "solution" / "actions.json").read_text("utf-8"))
    script = [("read_task", {}), *((s["tool"], s["arguments"]) for s in solution), ("finish", {})]
    Visitor(monkeypatch, script)
    seat = outside_seat("scripted", "none/at-all")
    record, folder = record_rollout(task, (seat,), tmp_path, outside.outside_contestant(0))
    assert record.verdict.passed
    assert (record.harness, record.model, record.agents) == ("outside-scripted", "none-at-all", ())
    assert rollouts.load_record(folder) == record


@needs_docker
@pytest.mark.skipif(sys.platform == "win32", reason="Ctrl+C cannot be caught this way on Windows")
def test_ctrl_c_grades_what_there_is():
    command = [
        sys.executable,
        "-m",
        "core.cli",
        "join",
        "basic_play_test",
        "--agent",
        "test",
        "--model",
        "none",
    ]
    with subprocess.Popen(
        command, cwd=REPO, stdout=subprocess.PIPE, encoding="utf-8", env=os.environ
    ) as process:
        address = next(line.strip() for line in process.stdout if line.startswith("  http"))

        async def begin():
            async with mcp.Client(address) as client:
                await client.call_tool("read_task", {})

        asyncio.run(begin())
        process.send_signal(signal.SIGINT)
        rest = process.stdout.read()
    assert process.returncode == 0
    assert "fail playglutamate/carrot_count_sheep_level_1/basic_play_test none" in rest
    _, folder = rest.split("basic_play_test none ", 1)[1].splitlines()[:2]
    folder = Path(folder.strip())
    assert (folder / "rollout.json").is_file() and folder.parent.parent == REPO / "runs"
    shutil.rmtree(folder.parent)


def test_ctrl_c_ends_an_attempt_on_windows_too():
    """Its event loop takes no signal handlers, which a loop that refuses them stands in for."""

    async def wait_for_the_key():
        over, loop = asyncio.Event(), asyncio.get_running_loop()

        def refuse(*_):
            raise NotImplementedError

        loop.add_signal_handler = refuse
        outside._on_interrupt(loop, over.set)
        loop.call_later(0.05, signal.raise_signal, signal.SIGINT)
        await asyncio.wait_for(over.wait(), 5)

    before = signal.getsignal(signal.SIGINT)
    try:
        asyncio.run(wait_for_the_key())
    finally:
        signal.signal(signal.SIGINT, before)
