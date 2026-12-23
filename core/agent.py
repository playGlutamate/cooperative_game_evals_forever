"""Runs a Claude model on the host with only the task's tools.

The login stays on the host: containers never see it. Built-in tools, settings and plugins are off.
"""

from __future__ import annotations

import base64
import tempfile
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    SdkMcpTool,
    SystemMessage,
    TextBlock,
    ToolUseBlock,
    create_sdk_mcp_server,
    query,
)

from core.containers import InfraError
from interfaces import AgentUsage, ImageContent, ToolResult, ToolSpec
from interfaces.serialization import JsonObject, content_hash

SYSTEM_PROMPT = (
    "You are an autonomous agent attempting a task. Nobody is watching, so never ask questions. "
    "Act only through the tools you are given, and keep going until the task is finished."
)
SERVER = "task"
# One tool result can hold an image, which is far over the SDK's 1 MB default.
MAX_MESSAGE_BYTES = 32 * 1024 * 1024
TOOL_WAIT_MS = str(60 * 60 * 1000)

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


def describe_content(result: ToolResult) -> list[JsonObject]:
    """Transcripts keep a hash in place of each image. Replays can redraw what the agent saw."""
    return [
        {"type": "image", "hash": content_hash(c.data_base64), "bytes": len(base64.b64decode(c.data_base64))}
        if isinstance(c, ImageContent)
        else c.to_json()
        for c in result.content
    ]


async def run_agent(
    run: AgentRun, *, model: str, effort: str | None, prompt: str, tools: list[ToolSpec], handler: Handler,
    max_turns: int,
) -> None:  # fmt: skip
    def make(spec: ToolSpec) -> SdkMcpTool[JsonObject]:
        async def handle(arguments: JsonObject) -> JsonObject:
            run.tool_calls += 1
            result = await handler(spec.name, arguments)
            run.transcript.append(
                {
                    "role": "tool",
                    "tool": spec.name,
                    "arguments": arguments,
                    "is_error": result.is_error,
                    "content": describe_content(result),
                }
            )
            return {"content": [c.to_json() for c in result.content], "is_error": result.is_error}

        return SdkMcpTool(spec.name, spec.description, spec.input_schema, handle)

    options = ClaudeAgentOptions(
        model=model,
        effort=effort,  # type: ignore[arg-type]  # validated by the CLI's own choices
        system_prompt=SYSTEM_PROMPT,
        tools=[],
        mcp_servers={SERVER: create_sdk_mcp_server(SERVER, tools=[make(t) for t in tools])},
        allowed_tools=[f"mcp__{SERVER}__{t.name}" for t in tools],
        strict_mcp_config=True,
        permission_mode="dontAsk",
        setting_sources=[],
        max_turns=max_turns,
        max_buffer_size=MAX_MESSAGE_BYTES,
        cwd=tempfile.mkdtemp(prefix="cge-agent-"),
        env={"MCP_TOOL_TIMEOUT": TOOL_WAIT_MS, "MAX_MCP_OUTPUT_TOKENS": "100000"},
    )
    run.transcript.append({"role": "user", "text": prompt})
    async for message in query(prompt=prompt, options=options):
        if isinstance(message, SystemMessage) and message.subtype == "init":
            offered = {str(t) for t in message.data.get("tools", [])}
            extra = sorted(t for t in offered if not t.startswith(f"mcp__{SERVER}__"))
            if extra:
                raise InfraError(f"the agent was offered tools outside the task: {extra}")
        elif isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    run.final_message = block.text
                    run.transcript.append({"role": "assistant", "text": block.text})
                elif isinstance(block, ToolUseBlock):
                    name = block.name.removeprefix(f"mcp__{SERVER}__")
                    run.transcript.append({"role": "assistant", "tool": name, "arguments": block.input})
        elif isinstance(message, ResultMessage):
            run.turns = message.num_turns
            usage = message.usage or {}
            run.input_tokens = sum(int(v) for k, v in usage.items() if k.endswith("input_tokens") and v)
            run.output_tokens = int(usage.get("output_tokens", 0))
            if message.is_error and message.subtype != "error_max_turns":
                raise InfraError(f"model run ended with {message.subtype}: {message.result or ''}")
