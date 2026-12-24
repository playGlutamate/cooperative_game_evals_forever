"""A Claude model, through the Claude Agent SDK: with a Claude login or `ANTHROPIC_API_KEY`.

The model gets the tools of its request and nothing else: no shell, no files, no settings of this machine. The
login stays here: neither a game nor a container ever sees it.
"""

from __future__ import annotations

import asyncio
import tempfile
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any

from playtester.agents.interface import JsonObject, PlayerError
from playtester.agents.loop import Answer, Image, Partner, Request, Used
from playtester.agents.player import play_with
from playtester.agents.prices import Price, claude_price
from playtester.agents.session import Session
from playtester.install import package

# One tool result can hold a picture, which is far over the SDK's 1 MB default.
MAX_MESSAGE_BYTES = 64 * 1024 * 1024
TOOL_WAIT_MS = str(60 * 60 * 1000)
NO_MODEL = "<synthetic>"  # on what Claude Code says by itself, such as that a login has ended
ENVIRONMENT = {"MCP_TOOL_TIMEOUT": TOOL_WAIT_MS, "MAX_MCP_OUTPUT_TOKENS": "100000"}


async def converse(request: Request, partner: Partner) -> None:
    """Returns when the model stops, or is stopped. Raises PlayerError if it could not be asked."""
    try:
        from claude_agent_sdk import (
            AssistantMessage,
            ClaudeAgentOptions,
            ClaudeSDKError,
            ResultMessage,
            SdkMcpTool,
            SystemMessage,
            TextBlock,
            ThinkingBlock,
            ToolUseBlock,
            create_sdk_mcp_server,
            query,
        )
    except ImportError:
        raise PlayerError(
            "a Claude player needs the package claude-agent-sdk", f"pip install {package('claude')}"
        ) from None
    prefix = f"mcp__{request.name}__"

    def make(name: str, description: str, schema: JsonObject) -> SdkMcpTool[JsonObject]:
        async def handle(arguments: JsonObject) -> JsonObject:
            return _as_mcp(await partner.call(name, arguments))

        return SdkMcpTool(name, description, schema, handle)

    tools = [make(t.name, t.description, t.schema) for t in request.tools]
    # The next message to the model, or None when there is none any more.
    more: asyncio.Queue[str | None] = asyncio.Queue()
    with tempfile.TemporaryDirectory(prefix=request.folder, ignore_cleanup_errors=True) as empty:
        options = ClaudeAgentOptions(
            model=request.model,
            effort=request.effort or None,  # type: ignore[arg-type]  # the server knows what is allowed
            system_prompt=request.system,
            tools=[],
            mcp_servers={request.name: create_sdk_mcp_server(request.name, tools=tools)},
            allowed_tools=[f"{prefix}{t.name}" for t in tools],
            strict_mcp_config=True,
            permission_mode="dontAsk",
            setting_sources=[],
            max_turns=request.max_turns,
            max_budget_usd=request.max_cost,
            max_buffer_size=MAX_MESSAGE_BYTES,
            cwd=empty,
            env=dict(ENVIRONMENT),
        )
        if request.thoughts:  # Otherwise nothing is said about it, as for an eval.
            options.thinking = {"type": "adaptive", "display": "summarized"}
        # Pictures go in only as a message, and then we have to say when there is no other one.
        streamed = partner.talks_back or bool(request.pictures)
        prompt = _messages(_first(request), more) if streamed else request.prompt
        try:
            async for message in query(prompt=prompt, options=options):
                if isinstance(message, SystemMessage) and message.subtype == "init":
                    offered = {str(t) for t in message.data.get("tools", [])}
                    if extra := sorted(t for t in offered if not t.startswith(prefix)):
                        raise PlayerError(f"the model was offered tools outside the {request.name}: {extra}")
                elif isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock):
                            partner.said(block.text)
                        elif isinstance(block, ThinkingBlock):
                            partner.thought(block.thinking)
                        elif isinstance(block, ToolUseBlock):
                            partner.called(block.name.removeprefix(prefix), block.input)
                    if message.usage:
                        partner.used_so_far(_used(message.usage), message.message_id)
                    if message.model and message.model != NO_MODEL:
                        partner.answered(message.model)
                elif isinstance(message, ResultMessage):
                    partner.settled(message.num_turns, _used(message.usage or {}), message.total_cost_usd)
                    _raise_if_failed(message, partner)
                    ended = message.is_error or partner.over
                    more.put_nowait(None if ended else partner.reminder())
        except ClaudeSDKError as error:
            if not partner.over:
                raise PlayerError(f"Claude could not play: {error}", "claude auth status") from error


def _first(request: Request) -> str | list[JsonObject]:
    if not request.pictures:
        return request.prompt
    pictures: list[JsonObject] = [
        {"type": "image", "source": {"type": "base64", "media_type": p.media_type, "data": p.base64}}
        for p in request.pictures
    ]
    return [{"type": "text", "text": request.prompt}, *pictures]


async def _messages(
    first: str | list[JsonObject], more: asyncio.Queue[str | None]
) -> AsyncIterator[JsonObject]:
    text: str | list[JsonObject] | None = first
    while text is not None:
        yield {
            "type": "user",
            "session_id": "",
            "message": {"role": "user", "content": text},
            "parent_tool_use_id": None,
        }
        text = await more.get()


def _raise_if_failed(message: Any, partner: Partner) -> None:
    if message.subtype == "error_max_budget_usd":
        partner.stopped("money")
    elif message.subtype == "error_max_turns":
        partner.stopped("turns")
    elif message.is_error and not partner.over:
        why = message.result or ", ".join(message.errors or []) or message.subtype
        raise PlayerError(
            f"the model run ended with {message.subtype}: {why}", "check your login with: claude auth status"
        )


def _used(usage: JsonObject) -> Used:
    cached = int(usage.get("cache_read_input_tokens") or 0)
    kept = int(usage.get("cache_creation_input_tokens") or 0)
    new = int(usage.get("input_tokens") or 0)
    return Used(new + cached + kept, int(usage.get("output_tokens") or 0), cached, kept)


def _as_mcp(answer: Answer) -> JsonObject:
    content: list[JsonObject] = [
        {"type": "image", "data": part.base64, "mimeType": part.media_type}
        if isinstance(part, Image)
        else {"type": "text", "text": part}
        for part in answer.content
    ]
    return {"content": content, "is_error": answer.is_error}


@dataclass(slots=True)
class ClaudePlayer:
    """Plays a playtest."""

    model: str
    effort: str = ""
    kind: str = "model"
    allowed: Sequence[str] = ()  # the models whose answers count. Empty: all

    @property
    def name(self) -> str:
        return self.model

    @property
    def price(self) -> Price | None:
        return claude_price(self.model)

    def play(self, session: Session) -> None:
        # As in every playtest so far, or old and new ones could not be compared.
        play_with(converse, session, self.model, self.effort, self.price, self.allowed, shown=False)
