"""How a model attempts a task, and what is written down of it.

The loops that talk to a model are in playtester/agents, for playtests and evals alike. `load` returns one of
them with the shape of `AgentLoop`. It gives the model the prompt and the task's tools and nothing else,
passes each tool call to `handler`, and fills in `run` as it goes. It raises `InfraError` when the attempt
could not be made, and returns when the model stops or is out of turns.
"""

from __future__ import annotations

import base64
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from core.errors import InfraError
from core.models import OPENAI_HARNESS
from interfaces import CLAUDE_HARNESS, AgentUsage, ImageContent, TextContent, ToolResult, ToolSpec
from interfaces.serialization import JsonObject, content_hash
from playtester.agents.interface import PlayerError, Tool, UsageError
from playtester.agents.loop import Answer, Image, Partner, Request, Used

SYSTEM_PROMPT = (
    "You are an autonomous agent attempting a task. Nobody is watching, so never ask questions. "
    "Act only through the tools you are given, and keep going until the task is finished."
)
JSON_TYPES: dict[str, type | tuple[type, ...]] = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}

LONG = 2000  # tokens. Below this, a count that does not grow means nothing
SHRANK = "The server counted no more tokens in this prompt than before, although it had grown."
DEEPEST = 50  # levels of lists and objects in one call

type Handler = Callable[[str, JsonObject], Awaitable[ToolResult]]


@dataclass(slots=True)
class AgentRun:
    """Filled in while the agent works, so a timeout still leaves a useful record."""

    transcript: list[JsonObject] = field(default_factory=list)
    final_message: str = ""
    tool_calls: int = 0
    turns: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    shrank: bool = False

    def usage(self) -> AgentUsage:
        return AgentUsage(self.turns, self.tool_calls, self.input_tokens, self.output_tokens)


class AgentLoop(Protocol):
    async def __call__(
        self, run: AgentRun, *, model: str, effort: str | None, prompt: str, tools: list[ToolSpec],
        handler: Handler, max_turns: int,
    ) -> None: ...  # fmt: skip


def load(harness: str) -> AgentLoop:
    """The loops are those of playtester. Each needs its own packages, so only one is loaded."""
    if harness == CLAUDE_HARNESS:
        from playtester.agents.claude import converse
    elif harness == OPENAI_HARNESS:
        from playtester.agents.openai import converse
    else:
        raise InfraError(f"there is no harness called {harness!r} here")

    async def run_agent(
        run: AgentRun, *, model: str, effort: str | None, prompt: str, tools: list[ToolSpec],
        handler: Handler, max_turns: int,
    ) -> None:  # fmt: skip
        run.transcript.append({"role": "user", "text": prompt})
        offered = [Tool(t.name, t.description, t.input_schema) for t in tools]
        request = Request(model, SYSTEM_PROMPT, prompt, offered, effort or "", max_turns=max_turns)
        # Claude's calls are checked by the SDK. The other loop passes on whatever the model asks for.
        partner = Eval(run, tools, handler, checks=harness == OPENAI_HARNESS)
        try:
            await converse(request, partner)
        except (PlayerError, UsageError) as error:
            raise InfraError(f"{error.message}. {error.fix}" if error.fix else error.message) from error

    return run_agent


def as_answer(result: ToolResult) -> Answer:
    return Answer(
        tuple(
            Image(c.data_base64, c.mime_type) if isinstance(c, ImageContent) else c.text
            for c in result.content
        ),
        result.is_error,
    )


class Eval(Partner):
    """Adds nothing: the model gets the prompt and the tools, and not a word more.

    tests/test_what_an_eval_sends.py pins that.
    """

    def __init__(self, run: AgentRun, tools: list[ToolSpec], handler: Handler, *, checks: bool) -> None:
        self.run, self.tools, self.handler, self.checks = run, tools, handler, checks
        self.longest = 0  # tokens that the server has counted in one prompt

    async def call(self, tool: str, arguments: JsonObject) -> Answer:
        if self.checks and (problem := refusal(self.tools, tool, arguments)):
            return self._refuse(tool, arguments, problem)
        return as_answer(await call_tool(self.run, self.handler, tool, arguments))

    def malformed(self, tool: str, problem: str) -> Answer:
        return self._refuse(tool, {}, refusal(self.tools, tool, None) or problem)

    def _refuse(self, tool: str, arguments: JsonObject, problem: str) -> Answer:
        self.run.tool_calls += 1
        refused = ToolResult((TextContent(f"Nothing was done: {problem}."),), is_error=True)
        note_result(self.run, tool, arguments, refused)
        return as_answer(refused)

    def said(self, text: str) -> None:
        self.run.final_message = text
        self.run.transcript.append({"role": "assistant", "text": text})

    def called(self, tool: str, arguments: JsonObject) -> None:
        self.run.transcript.append({"role": "assistant", "tool": tool, "arguments": arguments})

    def used(self, used: Used) -> None:
        # The conversation only grows. Some servers silently drop its beginning when it gets too long.
        if 0 < used.input <= self.longest and self.longest >= LONG and not self.run.shrank:
            self.run.shrank = True
            self.run.transcript.append({"role": "harness", "text": SHRANK})
        self.longest = max(self.longest, used.input)
        self.run.turns += 1
        self.run.input_tokens += used.input
        self.run.output_tokens += used.output

    def settled(self, turns: int, used: Used, cost: float | None) -> None:
        self.run.turns, self.run.input_tokens, self.run.output_tokens = turns, used.input, used.output

    def stopped(self, why: str) -> None:
        if why == "memory":
            note = "Stopped: the model's context is full."
            self.run.transcript.append({"role": "harness", "text": note})


def describe_content(result: ToolResult) -> list[JsonObject]:
    """Transcripts keep a hash in place of each image. Replays can redraw what the agent saw."""
    return [
        {"type": "image", "hash": content_hash(c.data_base64), "bytes": len(base64.b64decode(c.data_base64))}
        if isinstance(c, ImageContent)
        else c.to_json()
        for c in result.content
    ]


def plain(value: Any, depth: int = 0) -> Any:
    """The same JSON without what no file or container can take: broken letters, NaN and endless numbers.

    Models do send these. The rest of the call goes on, and a value that had to go is null.
    """
    match value:
        case bool() | None:
            return value
        case str():
            return value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
        case int():
            return value if abs(value) < 2**63 else None
        case float():
            return value if math.isfinite(value) else None
        case list() | tuple() if depth < DEEPEST:
            return [plain(v, depth + 1) for v in value]
        case dict() if depth < DEEPEST:
            return {plain(str(k)): plain(v, depth + 1) for k, v in value.items()}
    return None


async def call_tool(run: AgentRun, handler: Handler, tool: str, arguments: JsonObject) -> ToolResult:
    """Pass a call on to the task and write down what came back."""
    run.tool_calls += 1
    arguments = plain(arguments)
    result = await handler(tool, arguments)
    note_result(run, tool, arguments, result)
    return result


def note_result(run: AgentRun, tool: str, arguments: JsonObject, result: ToolResult) -> None:
    run.transcript.append(
        {
            "role": "tool",
            "tool": tool,
            "arguments": arguments,
            "is_error": result.is_error,
            "content": describe_content(result),
        }
    )


def bad_arguments(spec: ToolSpec, arguments: JsonObject) -> str | None:
    """What is wrong with a call. Small models often leave an argument out or send the wrong type."""
    properties: JsonObject = spec.input_schema.get("properties", {})
    for name in spec.input_schema.get("required", ()):
        if name not in arguments:
            return f"`{name}` is missing"
    for name, value in arguments.items():
        wanted = properties.get(name, {}).get("type")
        kind = JSON_TYPES.get(wanted) if isinstance(wanted, str) else None
        # In Python, True is also an integer.
        if kind and (not isinstance(value, kind) or (isinstance(value, bool) and wanted != "boolean")):
            return f"`{name}` must be of type {wanted}"
    return None


def refusal(tools: list[ToolSpec], name: str, arguments: JsonObject | None) -> str | None:
    """Why a call must not reach the task, or None. Leave `arguments` out to check only the name."""
    spec = next((t for t in tools if t.name == name), None)
    if spec is None:
        return f"there is no tool called {name!r}. The tools are: {', '.join(t.name for t in tools)}"
    return None if arguments is None else bad_arguments(spec, arguments)
