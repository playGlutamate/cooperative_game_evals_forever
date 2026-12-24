"""A Claude model as the player, through the Claude Agent SDK: with a Claude login or `ANTHROPIC_API_KEY`.

The model gets the playtest's tools and nothing else: no shell, no files, no settings of this machine.
"""

from __future__ import annotations

import asyncio
import tempfile
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from playtester.agents.interface import JsonObject, PlayerError, Reply
from playtester.agents.prices import Price, claude_price
from playtester.agents.session import FINISH, Session
from playtester.install import package

SERVER = "game"
SYSTEM = "You play a game to test it for its makers. Act only through the tools you are given."
REMIND = f"You stopped without a review. Call `{FINISH}` now, with what you saw so far."
MAX_MESSAGE_BYTES = 64 * 1024 * 1024
LAST_WORDS_SEC = 20.0  # for the closing line and the bill, after the review


@dataclass(slots=True)
class ClaudePlayer:
    model: str
    effort: str = ""
    kind: str = "model"

    @property
    def name(self) -> str:
        return self.model

    @property
    def price(self) -> Price | None:
        return claude_price(self.model)

    def play(self, session: Session) -> None:
        try:
            import claude_agent_sdk  # noqa: F401
        except ImportError:
            raise PlayerError(
                "a Claude player needs the package claude-agent-sdk", f"pip install {package('claude')}"
            ) from None
        asyncio.run(self._play(session))

    async def _play(self, session: Session) -> None:
        talk = asyncio.create_task(self._talk(session))
        over_since: float | None = None
        clock = asyncio.get_running_loop().time
        try:
            while not talk.done():
                await asyncio.wait({talk}, timeout=0.5)
                if session.seconds_left() <= 0:
                    session.end("out of time")
                    break
                if session.over:
                    over_since = over_since or clock()
                    if clock() - over_since > LAST_WORDS_SEC:
                        break
            if talk.done():
                talk.result()
        finally:
            talk.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await talk

    async def _talk(self, session: Session) -> None:
        from claude_agent_sdk import (
            ClaudeAgentOptions,
            ClaudeSDKClient,
            ClaudeSDKError,
            SdkMcpTool,
            create_sdk_mcp_server,
        )

        def make(name: str, description: str, schema: JsonObject) -> SdkMcpTool[JsonObject]:
            async def handle(arguments: JsonObject) -> JsonObject:
                return as_mcp(await asyncio.to_thread(session.call, name, arguments))

            return SdkMcpTool(name, description, schema, handle)

        tools = [make(t.name, t.description, t.schema) for t in session.tools]
        limit = session.limits.cost
        with tempfile.TemporaryDirectory(prefix="playtester-", ignore_cleanup_errors=True) as empty:
            options = ClaudeAgentOptions(
                model=self.model,
                effort=self.effort or None,  # type: ignore[arg-type]  # the server knows what is allowed
                system_prompt=SYSTEM,
                tools=[],
                mcp_servers={SERVER: create_sdk_mcp_server(SERVER, tools=tools)},
                allowed_tools=[f"mcp__{SERVER}__{t.name}" for t in tools],
                strict_mcp_config=True,
                permission_mode="dontAsk",
                setting_sources=[],
                max_turns=session.limits.actions * 2 + 20,
                max_budget_usd=limit,
                max_buffer_size=MAX_MESSAGE_BYTES,
                cwd=empty,
                env={"MCP_TOOL_TIMEOUT": "3600000", "MAX_MCP_OUTPUT_TOKENS": "100000"},
            )
            try:
                async with ClaudeSDKClient(options) as client:
                    bill = Bill(session, self.price)
                    await client.query(session.prompt)
                    await self._listen(client, session, bill)
                    if not session.over and session.review is None:
                        await client.query(REMIND)
                        await self._listen(client, session, bill)
            except ClaudeSDKError as error:
                if not session.over:
                    raise PlayerError(f"Claude could not play: {error}", "playtester doctor") from error
        session.end("stopped without a review")

    async def _listen(self, client: Any, session: Session, bill: Bill) -> None:
        from claude_agent_sdk import AssistantMessage, ResultMessage, SystemMessage, TextBlock

        async for message in client.receive_response():
            if isinstance(message, SystemMessage) and message.subtype == "init":
                offered = {str(t) for t in message.data.get("tools", [])}
                if extra := sorted(t for t in offered if not t.startswith(f"mcp__{SERVER}__")):
                    raise PlayerError(f"the model was offered tools outside the game: {extra}")
            elif isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        session.said(block.text)
                bill.add_turn(message.message_id, message.usage or {})
            elif isinstance(message, ResultMessage):
                bill.settle(message.total_cost_usd, message.usage or {})
                if message.subtype == "error_max_budget_usd":
                    session.end("the money for this playtest is used up")
                elif message.subtype == "error_max_turns":
                    session.end("too many turns")
                elif message.is_error and not session.over:
                    why = message.result or ", ".join(message.errors or []) or message.subtype
                    raise PlayerError(
                        f"Claude could not play: {why}", "check your login with: claude auth status"
                    )


class Bill:
    """Adds up what is known during the session, and corrects it when the SDK sends its own sum."""

    def __init__(self, session: Session, price: Price | None) -> None:
        self.session, self.price = session, price
        self.known = 0.0
        self.written = 0  # tokens, by the SDK's own sums
        self.seen: set[str | None] = set()

    def add_turn(self, message_id: str | None, usage: JsonObject) -> None:
        # One turn can arrive as several messages, each with the usage of the whole turn.
        if not usage or (message_id is not None and message_id in self.seen):
            return
        self.seen.add(message_id)
        new, out = int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0)
        cached = int(usage.get("cache_read_input_tokens") or 0)
        written = int(usage.get("cache_creation_input_tokens") or 0)
        cost = None
        if (p := self.price) is not None:
            cost = (new * p.input + cached * p.cached + written * p.written + out * p.output) / 1e6
            self.known += cost
        self.session.spend(turns=1, input_tokens=new + cached + written, output_tokens=out, cost=cost)

    def settle(self, total: float | None, usage: JsonObject) -> None:
        # The parts of a turn arrive before it is written to its end, so only this count is whole.
        self.written += int(usage.get("output_tokens") or 0)
        self.session.spend(output_tokens=self.written - self.session.spent.output_tokens)
        if total is not None:
            self.session.spend(cost=total - self.known)
            self.known = total


def as_mcp(reply: Reply) -> JsonObject:
    import base64

    content: list[JsonObject] = [{"type": "text", "text": reply.text}]
    if reply.picture is not None:
        data = base64.b64encode(reply.picture.data).decode()
        content.append({"type": "image", "data": data, "mimeType": reply.picture.media_type})
    return {"content": content, "is_error": reply.is_error}
