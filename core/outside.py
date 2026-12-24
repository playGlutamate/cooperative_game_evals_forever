"""Lets an agent that somebody else built attempt a task, over MCP.

`join` serves the task's tools on this machine only and waits for an agent such as Codex to connect. The
game or workspace runs in the usual container and the usual grader judges it, but the agent itself is NOT
isolated: it can have its own shell, files and internet, so it could read this repository. Its harness is
therefore recorded as `outside-<agent>`, and `catalog` keeps those results in a table of their own.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
import re
import secrets
import signal
import socket
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from core import doctor
from core.errors import InfraError, UsageError
from core.harness import AgentRun, call_tool, refusal
from core.models import OUTSIDE, outside_seat
from core.runner import Arena, Attempt, Contestant, finish_rollout, record_rollout
from core.tasks import REPO, Task, find_task
from interfaces import ImageContent, TextContent, ToolResult, ToolSpec
from interfaces.rollout import RunStatus
from interfaces.serialization import JsonObject

if TYPE_CHECKING:
    from mcp.server.lowlevel import Server

HOST = "127.0.0.1"
AGENT_NAME = re.compile(r"[a-z0-9][a-z0-9.-]*")
READ_TASK = ToolSpec(
    "read_task",
    "Read what you have to do. Call this first: the time limit starts now.",
    {"type": "object", "properties": {}},
)
FINISH = ToolSpec(
    "finish",
    "End the attempt when the task is done or you cannot go on. It is then graded and cannot be reopened.",
    {
        "type": "object",
        "properties": {
            "message": {"type": "string", "description": "Your closing message, if you have one."}
        },
    },
)
# Several agents have a `bash` of their own. A weak model that picks it works in the wrong place.
HOW_TO = (
    "Call read_task first, do what it says with the other tools of this server, then call finish. "
    "Your own shell and files are not part of the task."
)


def said(text: str, *, is_error: bool = False) -> ToolResult:
    return ToolResult((TextContent(text),), is_error=is_error)


@dataclass(slots=True)
class Desk:
    """Where the outside agent's calls arrive. One call at a time, and none after the end."""

    task: Task
    arena: Arena
    run: AgentRun = field(default_factory=AgentRun)
    started: asyncio.Event = field(default_factory=asyncio.Event)
    over: asyncio.Event = field(default_factory=asyncio.Event)
    problem: Exception | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    how_to: str = HOW_TO

    def __post_init__(self) -> None:
        taken = {t.name for t in self.arena.tools} & {READ_TASK.name, FINISH.name}
        if taken:
            raise InfraError(f"this task has tools of its own called {sorted(taken)}")

    def tools(self) -> list[ToolSpec]:
        return [READ_TASK, *self.arena.tools, FINISH]

    async def call(self, tool: str, arguments: JsonObject) -> ToolResult:
        async with self.lock:
            if self.over.is_set():
                return said("The attempt is over. There is nothing more to do.", is_error=True)
            if tool == READ_TASK.name:
                if not self.started.is_set():
                    self.run.transcript.append({"role": "user", "text": self.task.instruction(0)})
                    self.started.set()
                return said(self.task.instruction(0))
            if not self.started.is_set():
                return said("Nothing was done: call read_task first.", is_error=True)
            if problem := refusal(self.tools(), tool, arguments):
                return said(f"Nothing was done: {problem}.", is_error=True)
            if tool == FINISH.name:
                self.run.final_message = str(arguments.get("message", ""))
                if self.run.final_message:
                    self.run.transcript.append({"role": "assistant", "text": self.run.final_message})
                self.over.set()
                return said("The attempt has ended. It is being graded now, and you can stop.")
            return await self._pass_on(tool, arguments)

    async def _pass_on(self, tool: str, arguments: JsonObject) -> ToolResult:
        async def handler(name: str, given: JsonObject) -> ToolResult:
            return await self.arena.handler(0, name, given)

        self.run.transcript.append({"role": "assistant", "tool": tool, "arguments": arguments})
        try:
            return await call_tool(self.run, handler, tool, arguments)
        except Exception as error:  # noqa: BLE001 - raised again by the contestant, where it stops the attempt
            self.problem = error
            self.over.set()
            return said("The game has stopped working, so the attempt is over.", is_error=True)


class Counter(Protocol):
    """What `serving` needs. A `Desk` is one; a game that seats an agent beside people brings its own."""

    how_to: str

    def tools(self) -> list[ToolSpec]: ...

    async def call(self, tool: str, arguments: JsonObject) -> ToolResult: ...


def mcp_server(desk: Counter) -> Server[object]:
    import mcp_types as types
    from mcp.server.lowlevel import Server

    # True for every tool here, also a shell: its container has no network and is thrown away afterwards.
    # Without these, agents such as Codex ask a person to approve every call, or refuse if nobody can answer.
    harmless = types.ToolAnnotations(destructive_hint=False, open_world_hint=False)

    async def list_tools(ctx: object, params: object) -> types.ListToolsResult:
        return types.ListToolsResult(
            tools=[
                types.Tool(
                    name=t.name, description=t.description, input_schema=t.input_schema, annotations=harmless
                )
                for t in desk.tools()
            ]
        )

    async def call(ctx: object, params: types.CallToolRequestParams) -> types.CallToolResult:
        result = await desk.call(params.name, dict(params.arguments or {}))
        content: list[types.ContentBlock] = [
            types.ImageContent(type="image", data=c.data_base64, mime_type=c.mime_type)
            if isinstance(c, ImageContent)
            else types.TextContent(type="text", text=c.text)
            for c in result.content
        ]
        return types.CallToolResult(content=content, is_error=result.is_error)

    return Server("game", instructions=desk.how_to, on_list_tools=list_tools, on_call_tool=call)


@contextlib.asynccontextmanager
async def serving(desk: Counter, port: int):  # type: ignore[no-untyped-def]  # noqa: ANN201 - yields the address
    """Only this machine can connect, and only with the secret in the address."""
    import uvicorn

    class Quiet(uvicorn.Server):
        @contextlib.contextmanager
        def capture_signals(self) -> Iterator[None]:
            """Ctrl+C is ours: it ends the attempt and grades it."""
            yield

    listening = socket.socket()
    # As servers do, so that a port is free again right after the last attempt.
    if sys.platform != "win32":
        listening.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        listening.bind((HOST, port))
    except OSError as error:
        listening.close()
        raise UsageError(f"cannot use port {port}: {error.strerror}. Try another with --port") from error
    path = f"/{secrets.token_urlsafe(16)}/mcp"
    app = mcp_server(desk).streamable_http_app(streamable_http_path=path, host=HOST)
    config = uvicorn.Config(app, log_level="error", access_log=False, timeout_graceful_shutdown=2)
    server = Quiet(config)
    running = asyncio.create_task(server.serve(sockets=[listening]))
    try:
        while not server.started:
            if running.done():
                raise InfraError("the server for the agent did not start")
            await asyncio.sleep(0.02)
        yield f"http://{HOST}:{listening.getsockname()[1]}{path}"
    finally:
        # A moment for the answer to `finish` to leave.
        await asyncio.sleep(0.3)
        # Agents may keep a connection open. Cutting it is no error, so nobody needs to see a traceback.
        logging.getLogger("uvicorn.error").setLevel(logging.CRITICAL + 1)
        server.should_exit = True
        with contextlib.suppress(SystemExit):
            await running


def welcome(task: Task, address: str) -> str:
    return f"""
{task.id} is waiting for your agent at
  {address}

1. Open a second terminal in an EMPTY folder, not in this repository, which holds the answers.
2. Connect your agent to that address as an MCP server called `game`, then start it. For example:
     codex mcp add game --url {address}
     gemini mcp add --scope user --trust --transport http game {address}
   Other agents, and what to do if it does not work: docs/your-agent.md
3. Tell it: "Use the tools of the MCP server `game`. {HOW_TO}"

The limit is {task.agent_timeout_sec / 60:.0f} minutes from its first call. Ctrl+C here ends the attempt early
and grades it. This agent is not isolated, so the result is recorded apart from the others.
"""


def _on_interrupt(loop: asyncio.AbstractEventLoop, act: Callable[[], object]) -> None:
    """Ctrl+C, or a time limit of whoever started us, calls `act` instead of stopping the program."""
    # Tests run this outside the main thread, where nobody can take a signal.
    with contextlib.suppress(RuntimeError, ValueError):
        try:
            for number in (signal.SIGINT, signal.SIGTERM):
                loop.add_signal_handler(number, act)
        except NotImplementedError:  # Windows
            signal.signal(signal.SIGINT, lambda *_: loop.call_soon_threadsafe(act))


def outside_contestant(port: int) -> Contestant:
    async def play(task: Task, arena: Arena) -> Attempt:
        desk = Desk(task, arena)
        loop = asyncio.get_running_loop()
        _on_interrupt(loop, desk.over.set)
        status: RunStatus = "completed"
        async with serving(desk, port) as address:
            print(welcome(task, address), flush=True)
            first = [asyncio.create_task(e.wait()) for e in (desk.started, desk.over)]
            await asyncio.wait(first, return_when=asyncio.FIRST_COMPLETED)
            for waiting in first:
                waiting.cancel()
            if not desk.started.is_set():
                raise InfraError("no agent called read_task, so there is no attempt to grade")
            print("The agent has started.", flush=True)
            clock = time.monotonic()
            try:
                async with asyncio.timeout(task.agent_timeout_sec):
                    await desk.over.wait()
            except TimeoutError:
                status = "timeout"
                desk.over.set()
            seconds = time.monotonic() - clock
        if desk.problem:
            raise InfraError(f"a tool call failed: {desk.problem}") from desk.problem
        async with desk.lock:
            print("The attempt has ended. Grading it...", flush=True)
        # Turns and tokens are left out, because an outside agent does not tell us.
        return Attempt(status, (desk.run.transcript,), (desk.run.final_message,), (), seconds)

    return play


def cmd_join(args: argparse.Namespace) -> bool:
    task = find_task(args.task)
    if task.players != 1:
        raise UsageError(f"{task.path.name} has {task.players} players, and `join` can only seat one so far")
    if not AGENT_NAME.fullmatch(args.agent):
        raise UsageError("--agent must be lowercase letters, digits, dots and dashes, such as codex")
    lineup = (outside_seat(args.agent, args.model),)
    doctor.require("check")
    doctor.require_package("claude-agent-sdk", "mcp")
    record, folder = record_rollout(task, lineup, REPO / "runs", outside_contestant(args.port))
    print(finish_rollout(task, record, folder, post=args.post))
    signal.signal(signal.SIGINT, signal.default_int_handler)
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    join = commands.add_parser("join", help="let your own agent, such as Codex, attempt a task over MCP")
    join.add_argument("task", help="a task for one player")
    join.add_argument(
        "--agent", required=True, help=f"what the agent is, such as codex: filed as {OUTSIDE}codex"
    )
    join.add_argument("--model", required=True, help="the model it uses, as you know it")
    join.add_argument("--port", type=int, default=0, help="default: any free port")
    join.add_argument("--post", action="store_true", help="copy the result into the task's rollouts folder")
    join.set_defaults(run=cmd_join)
