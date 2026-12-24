"""What leaves this machine when a model attempts a task, down to the last word.

Old and new results stand under the same harness name, so a model has to meet a task exactly as the ones
before it did. If a test here fails, results from before and after your change cannot be compared: change the
code, not the test. The program in place of Claude Code and the server in place of OpenAI's are ours. No model
runs.
"""

import asyncio
import json
import os
import re
import sys

import pytest

from core.errors import InfraError
from core.harness import AgentRun, load
from interfaces import CLAUDE_HARNESS, ImageContent, TextContent, ToolResult, ToolSpec
from tests.stub_model_server import StubServer, says

SYSTEM = (
    "You are an autonomous agent attempting a task. Nobody is watching, so never ask questions. "
    "Act only through the tools you are given, and keep going until the task is finished."
)
ACT = ToolSpec(
    "act",
    "Move.",
    {"type": "object", "properties": {"steps": {"type": "integer"}}, "required": ["steps"]},
)
LOOK = ToolSpec("look", "Look.", {"type": "object", "properties": {}})
SEEN = ToolResult((TextContent("Here."), ImageContent("aGk=")))


def attempt(harness, *, effort=None, max_turns=7):
    """One attempt. `act` answers with an error, and `look` with a text and a picture."""
    run = AgentRun()

    async def handler(tool, arguments):
        if tool == "act":
            return ToolResult((TextContent("A wall."),), is_error=True)
        return SEEN

    asyncio.run(
        load(harness)(
            run, model="model-x", effort=effort, prompt="Win.", tools=[ACT, LOOK], handler=handler,
            max_turns=max_turns,
        )
    )  # fmt: skip
    return run


# Claude

PROGRAM = r'''#!%s
"""Stands in for Claude Code: writes down what the SDK sends, calls both tools and says one sentence."""
import json, os, sys

log = open(%r, "a", encoding="utf-8")


def note(kind, value):
    log.write(json.dumps([kind, value]) + "\n")
    log.flush()


def send(message):
    print(json.dumps(message), flush=True)


def ask(number, method, params):
    """A request to the tools, which live in the process of the SDK."""
    message = {"jsonrpc": "2.0", "id": number, "method": method, "params": params}
    request = {"subtype": "mcp_message", "server_name": "task", "message": message}
    send({"type": "control_request", "request_id": f"r{number}", "request": request})
    return json.loads(sys.stdin.readline())["response"]["response"]["mcp_response"].get("result")


if "-v" in sys.argv or "--version" in sys.argv:
    print("99.0.0 (Claude Code)")
    sys.exit()
note("argv", sys.argv[1:])
note("cwd", os.getcwd())
note("env", dict(os.environ))
turn = 0
for line in sys.stdin:
    message = json.loads(line)
    note("stdin", message)
    if message["type"] == "control_request":
        answer = {"subtype": "success", "request_id": message["request_id"], "response": {}}
        send({"type": "control_response", "response": answer})
    if message["type"] != "user":
        continue
    turn += 1
    names = ["mcp__task__act", "mcp__task__look"]
    send({"type": "system", "subtype": "init", "tools": names, "session_id": "s"})
    client = {"name": "x", "version": "1"}
    ask(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client})
    note("tools", ask(2, "tools/list", {})["tools"])
    for number, (name, given) in enumerate([("act", {"steps": 2}), ("look", {})], 3):
        content = [{"type": "tool_use", "id": f"t{number}", "name": f"mcp__task__{name}", "input": given}]
        send({"type": "assistant", "message": {"model": "m", "content": content}, "session_id": "s"})
        note("result", ask(number, "tools/call", {"name": name, "arguments": given}))
    text = {"model": "m", "content": [{"type": "text", "text": "Done."}]}
    send({"type": "assistant", "message": text, "session_id": "s"})
    usage = {"input_tokens": 5, "cache_read_input_tokens": 20, "cache_creation_input_tokens": 3}
    usage["output_tokens"] = 4
    send({"type": "result", "subtype": "success", "duration_ms": 1, "duration_api_ms": 1, "is_error": False,
          "num_turns": 3, "session_id": "s", "total_cost_usd": 0.5, "usage": usage, "result": "Done."})
'''


@pytest.fixture
def claude(tmp_path, monkeypatch):
    """Returns a function that makes an attempt, and gives the run and what the program was sent."""
    if sys.platform == "win32":
        pytest.skip("Windows cannot start a script in place of a program")
    transport = pytest.importorskip("claude_agent_sdk._internal.transport.subprocess_cli")
    log, program = tmp_path / "log", tmp_path / "claude"
    program.write_text(PROGRAM % (sys.executable, str(log)), encoding="utf-8")
    program.chmod(0o755)
    monkeypatch.setattr(transport.SubprocessCLITransport, "_find_cli", lambda self: str(program))

    def go(**options):
        run = attempt(CLAUDE_HARNESS, **options)
        sent = {}
        for line in log.read_text(encoding="utf-8").splitlines():
            kind, value = json.loads(line)
            sent.setdefault(kind, []).append(value)
        return run, sent

    return go


def flags(argv):
    """`--name value` as a dictionary. A flag without a value is True."""
    found = {}
    for number, word in enumerate(argv):
        if word.startswith("--"):
            name, equals, value = word.partition("=")
            following = argv[number + 1] if number + 1 < len(argv) else "--"
            found[name] = value if equals else True if following.startswith("--") else following
    return found


TRANSCRIPT = [
    {"role": "user", "text": "Win."},
    {"role": "assistant", "tool": "act", "arguments": {"steps": 2}},
    {
        "role": "tool", "tool": "act", "arguments": {"steps": 2}, "is_error": True,
        "content": [{"type": "text", "text": "A wall."}],
    },
    {"role": "assistant", "tool": "look", "arguments": {}},
    {
        "role": "tool", "tool": "look", "arguments": {}, "is_error": False,
        "content": [
            {"type": "text", "text": "Here."},
            {
                "type": "image", "bytes": 2,
                "hash": "sha256:35a1818d651b50538be060e534a661d659b614b97c917ff90527e2b463917cf0",
            },
        ],
    },
    {"role": "assistant", "text": "Done."},
]  # fmt: skip


def test_claude_is_started_with_these_flags_and_no_others(claude):
    _, sent = claude(effort="high")
    [argv] = sent["argv"]
    assert flags(argv) == {
        "--output-format": "stream-json", "--input-format": "stream-json", "--verbose": True,
        "--system-prompt": SYSTEM, "--tools": "", "--allowedTools": "mcp__task__act,mcp__task__look",
        "--max-turns": "7", "--model": "model-x", "--effort": "high", "--permission-mode": "dontAsk",
        "--mcp-config": '{"mcpServers": {"task": {"type": "sdk", "name": "task"}}}',
        "--strict-mcp-config": True, "--setting-sources": "",
    }  # fmt: skip


def test_claude_gets_no_effort_if_nobody_chose_one(claude):
    _, sent = claude()
    assert "--effort" not in flags(sent["argv"][0])


def test_claude_starts_in_an_empty_folder_with_these_variables(claude):
    _, sent = claude()
    [cwd], [env] = sent["cwd"], sent["env"]
    assert re.fullmatch(r"cge-agent-\w+", os.path.basename(cwd))
    new = {k: v for k, v in env.items() if os.environ.get(k) != v}
    # These come from the SDK itself.
    for name in (
        "CLAUDE_AGENT_SDK_VERSION",
        "CLAUDE_CODE_SDK_READS_SESSION_STATE",
        "CLAUDE_CODE_ENTRYPOINT",
        "PWD",
    ):
        new.pop(name, None)
    assert new == {"MCP_TOOL_TIMEOUT": "3600000", "MAX_MCP_OUTPUT_TOKENS": "100000"}


def test_claude_is_told_the_prompt_and_nothing_more(claude):
    """The model stops without another word from us: no reminder, no question."""
    _, sent = claude()
    start, prompt = sent["stdin"]
    assert start["request"] == {"subtype": "initialize", "hooks": None}
    message = {"role": "user", "content": "Win."}
    assert prompt == {"type": "user", "session_id": "", "message": message, "parent_tool_use_id": None}


def test_claude_sees_the_tools_and_their_answers_as_the_task_gives_them(claude):
    run, sent = claude()
    assert sent["tools"] == [
        [{"name": t.name, "description": t.description, "inputSchema": t.input_schema} for t in (ACT, LOOK)]
    ]
    here, picture = (
        {"type": "text", "text": "Here."},
        {"type": "image", "data": "aGk=", "mimeType": "image/png"},
    )
    assert sent["result"] == [
        {"content": [{"type": "text", "text": "A wall."}], "isError": True},
        {"content": [here, picture], "isError": False},
    ]
    assert run.transcript == TRANSCRIPT
    assert (run.final_message, run.turns, run.tool_calls) == ("Done.", 3, 2)
    assert (run.input_tokens, run.output_tokens) == (28, 4)


# OpenAI

FUNCTIONS = [
    {
        "type": "function",
        "function": {"name": t.name, "description": t.description, "parameters": t.input_schema},
    }
    for t in (ACT, LOOK)
]
START = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "Win."}]


@pytest.fixture
def openai(monkeypatch):
    """Returns a function that makes an attempt against these replies, and gives the run and the server."""

    def go(*replies, **options):
        with StubServer(*replies) as server:
            monkeypatch.setenv("OPENAI_BASE_URL", server.url)
            monkeypatch.setenv("OPENAI_API_KEY", "a-key")
            return attempt("openai-chat", **options), server

    return go


def asked(number, name, arguments):
    return {"id": f"id_{number}", "type": "function", "function": {"name": name, "arguments": arguments}}


def test_an_openai_server_gets_these_requests_and_no_others(openai):
    replies = [
        says("I look.", ("act", {"steps": 2}), ("look", {})),
        says(None, ("look", {}), ("fly", {}), ("act", "{steps"), ("act", {"steps": "two"})),
        says("Done."),
    ]
    run, server = openai(*replies)
    here = "Here.\n[picture 1 is in the next message]"
    url = {"url": "data:image/png;base64,aGk="}
    pictures = {
        "role": "user",
        "content": [
            {"type": "text", "text": "The 1 picture(s) from your tool calls, in order:"},
            {"type": "image_url", "image_url": url},
        ],
    }
    first = [
        *START,
        {
            "role": "assistant", "content": "I look.",
            "tool_calls": [asked(0, "act", '{"steps": 2}'), asked(1, "look", "{}")],
        },
        {"role": "tool", "tool_call_id": "id_0", "content": "Error: A wall."},
        {"role": "tool", "tool_call_id": "id_1", "content": here},
        pictures,
    ]  # fmt: skip
    no_tool = "there is no tool called 'fly'. The tools are: act, look"
    second = [
        *first,
        {
            "role": "assistant", "content": None,
            "tool_calls": [
                asked(0, "look", "{}"), asked(1, "fly", "{}"), asked(2, "act", "{steps"),
                asked(3, "act", '{"steps": "two"}'),
            ],
        },
        {"role": "tool", "tool_call_id": "id_0", "content": here},
        {"role": "tool", "tool_call_id": "id_1", "content": f"Error: Nothing was done: {no_tool}."},
        {
            "role": "tool", "tool_call_id": "id_2",
            "content": "Error: Nothing was done: the arguments are not valid JSON.",
        },
        {
            "role": "tool", "tool_call_id": "id_3",
            "content": "Error: Nothing was done: `steps` must be of type integer.",
        },
        pictures,
    ]  # fmt: skip
    assert server.requests == [
        {"model": "model-x", "messages": messages, "tools": FUNCTIONS} for messages in (START, first, second)
    ]
    assert (run.final_message, run.turns, run.tool_calls) == ("Done.", 3, 6)
    assert run.transcript[:2] == [{"role": "user", "text": "Win."}, {"role": "assistant", "text": "I look."}]
    assert run.transcript[2:6] == TRANSCRIPT[1:5]
    assert [e["is_error"] for e in run.transcript if e["role"] == "tool"] == [
        True,
        False,
        False,
        True,
        True,
        True,
    ]


def test_an_openai_server_gets_the_effort_only_if_somebody_chose_one(openai):
    _, server = openai(says("Done."), effort="high")
    assert server.requests == [
        {"model": "model-x", "messages": START, "tools": FUNCTIONS, "reasoning_effort": "high"}
    ]


def test_an_openai_server_gets_these_headers(openai):
    _, server = openai(says("Done."))
    [headers] = server.headers
    for name in ("Host", "Content-Length", "Accept-Encoding", "Connection"):
        headers.pop(name, None)
    assert {k.lower(): v for k, v in headers.items()} == {
        "content-type": "application/json", "authorization": "Bearer a-key",
        "user-agent": "cooperative-game-evals",
    }  # fmt: skip


def test_an_openai_model_has_exactly_the_turns_of_the_task(openai):
    run, server = openai(says(None, ("look", {})), max_turns=3)
    assert (run.turns, len(server.requests)) == (3, 3)
    assert run.transcript[-1]["role"] == "tool"


def test_an_openai_model_without_eyes_is_not_given_an_easier_task(openai):
    """A playtest goes on without pictures. An eval must not: that would be another task."""
    blind = (400, {"error": {"message": "this model does not support image input"}})
    with pytest.raises(InfraError, match="400"):
        openai(says(None, ("look", {})), blind)


def test_a_full_memory_ends_an_openai_attempt_without_another_word(openai):
    full = (400, {"error": {"message": "maximum context length is 4096 tokens"}})
    run, server = openai(says(None, ("look", {})), full)
    assert len(server.requests) == 2 and run.turns == 1
    assert run.transcript[-1] == {"role": "harness", "text": "Stopped: the model's context is full."}
