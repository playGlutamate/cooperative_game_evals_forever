"""The Claude harness with the SDK's `query` replaced, so no model runs and no login is needed."""

import asyncio

import pytest

from core.errors import InfraError, UsageError
from core.harness import AgentRun, load
from core.models import refuse_unknown_family
from interfaces import CLAUDE_HARNESS, TextContent, ToolResult, ToolSpec

sdk = pytest.importorskip("claude_agent_sdk")
LOOK = ToolSpec("look", "Look.", {"type": "object", "properties": {}})


def attempt(monkeypatch, messages):
    from core import agent

    seen = {}

    async def query(*, prompt, options):
        seen.update(prompt=prompt, options=options)
        for message in messages:
            yield message

    async def handler(tool, arguments):
        return ToolResult((TextContent("done"),))

    monkeypatch.setattr(agent, "query", query)
    run = AgentRun()
    loop = load(CLAUDE_HARNESS)
    asyncio.run(
        loop(run, model="claude-x", effort=None, prompt="Win.", tools=[LOOK], handler=handler, max_turns=7)
    )
    return run, seen["options"]


def offered(*tools):
    return sdk.SystemMessage(subtype="init", data={"tools": list(tools)})


def test_the_model_gets_the_tasks_tools_and_nothing_else(monkeypatch):
    run, options = attempt(monkeypatch, [offered("mcp__task__look")])
    assert (options.model, options.max_turns, options.permission_mode) == ("claude-x", 7, "dontAsk")
    assert (options.tools, options.setting_sources) == ([], [])
    assert options.strict_mcp_config and list(options.mcp_servers) == ["task"]
    assert options.allowed_tools == ["mcp__task__look"]
    assert run.transcript == [{"role": "user", "text": "Win."}]


@pytest.mark.parametrize("extra", ["Bash", "mcp__other__look"])
def test_any_other_tool_stops_the_attempt(monkeypatch, extra):
    with pytest.raises(InfraError, match="outside the task"):
        attempt(monkeypatch, [offered("mcp__task__look", extra)])


def test_another_makers_model_is_not_sent_to_claude_code():
    refuse_unknown_family(["claude-opus-5-6", "opus", "openai:gpt-5", "claude:mine"])
    with pytest.raises(UsageError, match="openai:gpt-5"):
        refuse_unknown_family(["gpt-5"])
