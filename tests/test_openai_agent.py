"""The OpenAI-compatible harness against a local stub server. No real model or service is involved."""

import asyncio
import dataclasses
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
from pathlib import Path

import pytest

from core import containers, doctor
from core.errors import InfraError
from core.harness import AgentRun, load
from core.models import OPENAI_HARNESS, seat
from core.probes import PROBE_IMAGE
from core.replay import find_rollout
from core.rollouts import load_record
from core.runner import BASH, Arena, finish_rollout, model_contestant, record_rollout, workspace_tool
from core.tasks import REPO, find_task
from interfaces import AgentUsage, ImageContent, TextContent, ToolResult, ToolSpec
from playtester.agents import openai as openai_agent
from playtester.errors import PlaytesterError
from tests.stub_model_server import StubServer, says

KEY = "stub-key-that-must-never-be-written-down"
ACT = ToolSpec(
    "act",
    "Move.",
    {
        "type": "object",
        "properties": {"steps": {"type": "integer"}, "why": {"type": "string"}},
        "required": ["steps"],
    },
)
LOOK = ToolSpec("look", "Look.", {"type": "object", "properties": {}})


@pytest.fixture
def serve(monkeypatch):
    """Start a stub and point the harness at it."""
    started = []

    def start(*replies):
        server = StubServer(*replies).__enter__()
        started.append(server)
        monkeypatch.setenv("OPENAI_BASE_URL", server.url)
        monkeypatch.setenv("OPENAI_API_KEY", KEY)
        monkeypatch.setattr(openai_agent, "RETRY_SEC", 0.001)
        return server

    yield start
    for server in started:
        server.__exit__()


def attempt(*, result=None, max_turns=10, effort=None):
    """Run the loop with two tools. Returns the record and the calls that reached the task."""
    run, reached = AgentRun(), []

    async def handler(tool, arguments):
        reached.append((tool, arguments))
        return result or ToolResult((TextContent(f"{tool} done"),))

    asyncio.run(
        load(OPENAI_HARNESS)(
            run,
            model="stub",
            effort=effort,
            prompt="Win.",
            tools=[ACT, LOOK],
            handler=handler,
            max_turns=max_turns,
        )
    )
    return run, reached


def test_it_plays_until_the_model_stops(serve):
    server = serve(says("I look.", ("look", {})), says(None, ("act", {"steps": 2})), says("Finished."))
    run, reached = attempt(effort="high")
    assert reached == [("look", {}), ("act", {"steps": 2})]
    assert (run.turns, run.tool_calls, run.input_tokens, run.output_tokens) == (3, 2, 30, 6)
    assert run.final_message == "Finished."
    assert [(e["role"], e.get("tool") or e.get("text")) for e in run.transcript] == [
        ("user", "Win."),
        ("assistant", "I look."),
        ("assistant", "look"),
        ("tool", "look"),
        ("assistant", "act"),
        ("tool", "act"),
        ("assistant", "Finished."),
    ]
    first, *_, last = server.requests
    assert (first["model"], first["reasoning_effort"]) == ("stub", "high")
    assert [m["role"] for m in first["messages"]] == ["system", "user"]
    assert [m["role"] for m in last["messages"]][2:] == ["assistant", "tool", "assistant", "tool"]
    assert last["messages"][-1] == {"role": "tool", "tool_call_id": "id_0", "content": "act done"}


def test_every_request_offers_the_tools_of_the_task_and_no_others(serve):
    server = serve(says(None, ("look", {})), says("Done."))
    attempt()
    for request in server.requests:
        assert [t["function"]["name"] for t in request["tools"]] == ["act", "look"]
        assert request["tools"][0]["function"]["parameters"] == ACT.input_schema
        assert set(request) == {"model", "messages", "tools"}


@pytest.mark.parametrize(
    ("call", "answer"),
    [
        (("bash", {"command": "id"}), "there is no tool called 'bash'. The tools are: act, look"),
        (("act", "{steps: 2"), "not valid JSON"),
        (("act", "[2]"), "must be a JSON object"),
        (("act", {}), "`steps` is missing"),
        (("act", {"steps": "two"}), "`steps` must be of type integer"),
        (("act", {"steps": True}), "`steps` must be of type integer"),
    ],
)
def test_a_malformed_call_goes_back_to_the_model_and_never_reaches_the_task(serve, call, answer):
    server = serve(says(None, call), says("Sorry."))
    run, reached = attempt()
    assert reached == []
    assert server.requests[1]["messages"][-1]["content"].startswith("Error: Nothing was done: ")
    assert answer in server.requests[1]["messages"][-1]["content"]
    assert run.transcript[-2]["is_error"] and run.tool_calls == 1


def test_a_call_without_arguments_or_an_id_still_works(serve):
    server = serve(says(None, ("look", "")), says("Done."))
    server.replies[0][1]["choices"][0]["message"]["tool_calls"][0].pop("id")
    _, reached = attempt()
    assert reached == [("look", {})]
    asked, answered = server.requests[1]["messages"][-2:]
    assert asked["tool_calls"][0]["id"] == answered["tool_call_id"]


def test_pictures_follow_the_tool_messages(serve):
    server = serve(says(None, ("look", {}), ("look", {})), says("Done."))
    run, _ = attempt(result=ToolResult((TextContent("Here."), ImageContent("aGk="))))
    first, second, pictures = server.requests[1]["messages"][-3:]
    assert first["content"] == "Here.\n[picture 1 is in the next message]"
    assert (first["role"], second["role"], pictures["role"]) == ("tool", "tool", "user")
    urls = [part["image_url"]["url"] for part in pictures["content"][1:]]
    assert urls == ["data:image/png;base64,aGk="] * 2
    assert "aGk=" not in json.dumps(run.transcript)


def test_it_stops_when_the_turns_are_used_up(serve):
    server = serve(says(None, ("look", {})))
    run, reached = attempt(max_turns=3)
    assert (run.turns, len(reached), len(server.requests)) == (3, 3, 3)


def test_a_busy_server_is_asked_again(serve):
    busy = (429, {"error": {"message": "slow down"}}, {"Retry-After": "0"})
    server = serve(busy, (503, b"not JSON"), says("Done."))
    run, _ = attempt()
    assert (run.final_message, run.turns, len(server.requests)) == ("Done.", 1, 3)


@pytest.mark.parametrize(
    ("reply", "message", "requests"),
    [
        ((401, {"error": {"message": f"bad key {KEY}"}}), r"401: bad key \[key\]", 1),
        ((404, {"error": "no such model"}), "404: no such model", 1),
        ((429, {"error": {"message": "pay", "code": "insufficient_quota"}}), "429: pay", 1),
        ((500, {"error": {"message": "broken"}}), "500: broken", openai_agent.RETRIES + 1),
        ((200, {"error": {"message": "upstream"}}), "upstream", 1),
        ((200, {"choices": []}), "without a message", 1),
        ((200, b"<html>"), "not an answer", 1),
        ((302, b"", {"Location": "http://example.com/v1"}), "302", 1),
        ((400, {"error": {"code": "context_length_exceeded", "message": ""}}), "prompt alone", 1),
    ],
)
def test_a_server_problem_is_never_scored_and_never_shows_the_key(serve, reply, message, requests):
    server = serve(reply)
    with pytest.raises(InfraError, match=message) as caught:
        attempt()
    assert KEY not in str(caught.value)
    assert len(server.requests) == requests


@pytest.mark.parametrize(
    ("replies", "hint"),
    [
        ([(400, {"error": {"message": "library/x does not support tools"}})], "supports tool calls"),
        ([(400, {"error": '"auto" tool choice requires --enable-auto-tool-choice'})], "switched on"),
        ([(404, {"error": "?"}), (200, {"data": [{"id": "stub:8b"}, {"id": "b"}]})], "Did you mean stub:8b"),
        ([(404, b"404 page not found")], "usually ends in /v1"),
    ],
)
def test_common_refusals_say_what_to_do(serve, replies, hint):
    serve(*replies)
    with pytest.raises(InfraError, match=re.escape(hint)):
        attempt()


def test_a_model_that_only_writes_is_pointed_out():
    task = find_task("basic_play_test")
    record = load_record(find_rollout("basic_play_test"))
    assert "NOTE" not in finish_rollout(task, record, Path("x"), post=False)
    silent = dataclasses.replace(record, agents=(AgentUsage(1, 0, 10, 10),))
    assert "used no tool at all" in finish_rollout(task, silent, Path("x"), post=False)


def test_after_a_run_it_says_how_to_watch_it_and_which_step_is_next():
    record = load_record(find_rollout("basic_play_test"))
    lost = dataclasses.replace(record, verdict=dataclasses.replace(record.verdict, passed=False))
    folder = REPO / "runs" / "a run" / "rollout"

    def told(name, record):
        return finish_rollout(find_task(name), record, folder, post=False)

    assert f'replay "{folder.relative_to(REPO)}"' in told("night_bot", record)
    assert "next step up: halfway_bot." in told("night_bot", record)
    assert "one step down: safe_till_dawn." in told("night_bot", lost)
    for name, end in (("build_the_bot", record), ("safe_till_dawn", lost), ("basic_play_test", record)):
        assert " step " not in told(name, end)
    assert "watch it" not in told("night_bot", dataclasses.replace(record, has_replay=False))


def test_the_doctor_notices_a_missing_v1(monkeypatch):
    def request(self, path, body=None, timeout=0, client=""):
        if not self.url.endswith("/v1"):
            raise urllib.error.HTTPError(self.url, 404, "", {}, None)
        return {"data": []}

    monkeypatch.setattr(openai_agent.Server, "request", request)
    monkeypatch.setenv("OPENAI_BASE_URL", " http://localhost:11434 ")
    need = doctor._openai()
    assert (need.ok, need.fix) == (False, "export OPENAI_BASE_URL=http://localhost:11434/v1")


def test_a_full_context_ends_the_attempt_but_keeps_it(serve):
    full = (400, {"error": {"message": "This model's maximum context length is 4096 tokens."}})
    serve(says(None, ("act", {"steps": 1})), full)
    run, reached = attempt()
    assert len(reached) == 1
    assert run.transcript[-1] == {"role": "harness", "text": "Stopped: the model's context is full."}


def test_giving_up_does_not_wait_for_a_slow_server():
    async def scenario():
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.05):
                await openai_agent.in_thread(lambda: time.sleep(30))

    began = time.monotonic()
    asyncio.run(scenario())
    assert time.monotonic() - began < 5


def test_openai_itself_needs_a_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    with pytest.raises(PlaytesterError, match="OPENAI_API_KEY"):
        openai_agent.Server.from_environment()
    monkeypatch.setenv("OPENAI_BASE_URL", "localhost:11434")
    with pytest.raises(PlaytesterError, match="http://"):
        openai_agent.Server.from_environment()


@pytest.mark.parametrize(
    ("reply", "ok", "words"),
    [
        ((200, {"data": [{"id": "a"}, {"id": "b"}]}), True, "2 model(s)"),
        ((404, b""), True, "no list"),
        ((401, b""), False, "refused the key"),
        ((200, b"<html>"), False, "not such a server"),
    ],
)
def test_the_doctor_asks_the_server(serve, reply, ok, words):
    serve(reply)
    need = doctor._openai()
    assert need.ok is ok and words in need.detail
    assert KEY not in repr(need)


def test_the_doctor_says_when_no_server_is_chosen_or_running(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    assert doctor._openai().detail == "none chosen"
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    assert "nothing answers" in doctor._openai().detail


def docker_works():
    try:
        return subprocess.run(["docker", "version"], capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


# On Linux, CI must have Docker. Its machines for Windows and macOS have none that runs our containers.
IN_CI = bool(os.environ.get("CI"))
needs_docker = pytest.mark.skipif(
    sys.platform != "linux" if IN_CI else not docker_works(), reason="needs Docker"
)


@needs_docker
def test_a_scripted_game_is_won_in_the_real_containers(serve, tmp_path):
    """The whole path, with our own solution as the script: this shows that the harness works, not a model."""
    task = find_task("basic_play_test")
    solution = json.loads((task.directory / "solution" / "actions.json").read_text("utf-8"))
    serve(*(says(None, (s["tool"], s["arguments"])) for s in solution), says("Won."))
    record, folder = record_rollout(task, task.lineup(["openai:stub/scripted:1"]), tmp_path)
    assert record.verdict.passed and record.has_replay
    [player] = record.players
    assert (record.harness, record.model) == ("openai-chat", "stub-scripted-1")
    assert (player.requested, player.server) == ("stub/scripted:1", "other")
    written = b"".join(p.read_bytes() for p in folder.rglob("*") if p.is_file()).decode(errors="replace")
    assert KEY not in written and "127.0.0.1" not in written


@needs_docker
def test_the_agents_shell_cannot_see_the_key_the_host_or_a_network(serve):
    look = "env; cat /proc/net/route; ls /var/run/docker.sock; ls /home; cat /proc/1/environ"
    serve(says(None, ("bash", {"command": look})), says("Done."))
    containers.docker("pull", "-q", PROBE_IMAGE, timeout=300)

    async def leave(player):
        pass

    with containers.Workspace(PROBE_IMAGE, "/tmp") as workspace:

        async def handler(player, tool, arguments):
            return workspace_tool(workspace, tool, arguments)

        task = find_task("multi_view")
        play = model_contestant(task.lineup(["openai:stub"]))
        played = asyncio.run(play(task, Arena([BASH], handler, leave, workspace)))
    [seen] = [e["content"][0]["text"] for e in played.transcripts[0] if e["role"] == "tool"]
    assert "PATH=" in seen, "the command did run"
    assert KEY not in seen and "OPENAI" not in seen
    assert "eth0" not in seen
    assert "docker.sock': No such file" in seen


def test_seats_can_use_different_harnesses():
    claude, local = seat("claude-opus-5-6", "high"), seat("openai:qwen/qwen3:8b")
    assert (claude.harness, claude.requested, claude.server) == ("claude-agent-sdk", None, None)
    assert (local.model, local.requested) == ("qwen-qwen3-8b", "qwen/qwen3:8b")
    assert seat("claude:my-model").model == "my-model"
