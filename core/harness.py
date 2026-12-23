"""What every way of running a model shares.

A harness is an async function `run_agent` with the shape of `AgentLoop`. It gives the model the prompt and
the task's tools and nothing else, passes each tool call to `handler`, and fills in `run` as it goes. It
raises `InfraError` when the attempt could not be made, and returns when the model stops or is out of turns.
"""

from __future__ import annotations

import base64
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from importlib import import_module
from typing import Any, Protocol, cast

from core.errors import InfraError
from core.models import OPENAI_HARNESS
from interfaces import CLAUDE_HARNESS, AgentUsage, ImageContent, ToolResult, ToolSpec
from interfaces.serialization import JsonObject, content_hash

SYSTEM_PROMPT = (
    "You are an autonomous agent attempting a task. Nobody is watching, so never ask questions. "
    "Act only through the tools you are given, and keep going until the task is finished."
)
# Imported only when used, so that one harness does not need the other's packages.
MODULES = {CLAUDE_HARNESS: "core.agent", OPENAI_HARNESS: "core.openai_agent"}

JSON_TYPES: dict[str, type | tuple[type, ...]] = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}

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

    def usage(self) -> AgentUsage:
        return AgentUsage(self.turns, self.tool_calls, self.input_tokens, self.output_tokens)


class AgentLoop(Protocol):
    async def __call__(
        self, run: AgentRun, *, model: str, effort: str | None, prompt: str, tools: list[ToolSpec],
        handler: Handler, max_turns: int,
    ) -> None: ...  # fmt: skip


def load(harness: str) -> AgentLoop:
    if harness not in MODULES:
        raise InfraError(f"there is no harness called {harness!r} here")
    return cast(AgentLoop, import_module(MODULES[harness]).run_agent)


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
