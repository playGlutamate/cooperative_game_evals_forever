import asyncio
import dataclasses

import pytest

from core.harness import plain
from core.runner import Arena, TurnTaker, model_contestant, oracle, workspace_tool
from interfaces import TextContent, ToolCall, ToolResult, canonical_json


def said(text, **options):
    return ToolResult((TextContent(text),), **options)


class FakeSession:
    """Players 0 and 1 move in turn. `move` asks the runner to `look`, which waits for the next turn."""

    def __init__(self):
        self.turn = 0
        self.gone = set()
        self.log = []

    async def call(self, call: ToolCall) -> ToolResult:
        if call.player != self.turn:
            return said("not yet", wait=True)
        if call.tool == "look":
            return said(f"your turn {call.player}")
        if call.tool == "bad":
            return said("no such move", is_error=True)
        self.log.append(call.player)
        self._advance()
        return said("moved", follow_up="look")

    async def leave(self, player: int) -> None:
        self.gone.add(player)
        if self.turn == player:
            self._advance()

    def _advance(self):
        other = 1 - self.turn
        self.turn = self.turn if other in self.gone else other


def run(scenario):
    async def limited():
        async with asyncio.timeout(5):
            return await scenario

    return asyncio.run(limited())


def texts(result):
    return [c.text for c in result.content]


def test_players_wait_for_their_turn_and_get_the_follow_up():
    session = FakeSession()

    async def scenario():
        turns = TurnTaker(session)

        async def player(number):
            results = [await turns.call(number, "move", {}) for _ in range(2)]
            await turns.leave(number)
            return results

        # Player 1 starts first and must still wait.
        second = asyncio.create_task(player(1))
        await asyncio.sleep(0)
        return await asyncio.gather(player(0), second)

    first, second = run(scenario())
    assert session.log == [0, 1, 0, 1]
    assert [texts(r) for r in first] == [["moved", "your turn 0"]] * 2
    assert texts(second[0]) == ["moved", "your turn 1"]


def test_leaving_wakes_the_player_who_waits():
    session = FakeSession()

    async def scenario():
        turns = TurnTaker(session)
        waiting = asyncio.create_task(turns.call(1, "look", {}))
        await asyncio.sleep(0.01)
        assert not waiting.done()
        await turns.leave(0)
        return await waiting

    assert texts(run(scenario())) == ["your turn 1"]


def test_an_error_goes_back_without_a_follow_up():
    result = run(TurnTaker(FakeSession()).call(0, "bad", {}))
    assert result.is_error
    assert texts(result) == ["no such move"]


def test_caches_from_a_test_run_do_not_reach_the_solution(repo):
    solution = repo.task.directory / "solution"
    (solution / "bot" / "__pycache__").mkdir(parents=True)
    (solution / "solve.sh").write_text("", encoding="utf-8")
    copied = []

    class Workspace:
        def copy_in(self, source, target):
            copied.extend(sorted(p.relative_to(source).as_posix() for p in source.rglob("*")))
            assert target == "/solution"

        def bash(self, command, timeout):
            return 0, ""

    run(oracle(repo.task, Arena([], None, None, Workspace())))
    assert copied == ["bot", "solve.sh"]


def test_every_seat_gets_its_own_model_and_effort(repo, monkeypatch):
    agent = pytest.importorskip("core.agent")
    seen = []

    async def fake(run, *, model, effort, prompt, **options):
        seen.append((model, effort, prompt))

    async def leave(player):
        pass

    monkeypatch.setattr(agent, "run_agent", fake)
    task = dataclasses.replace(repo.task, players=2)
    contestant = model_contestant(task.lineup(["a", "b"], ["high", "default"]))
    played = run(contestant(task, Arena([], None, leave, None)))
    assert seen == [("a", "high", "You are player 1."), ("b", None, "You are player 2.")]
    assert len(played.usage) == 2


def test_what_no_file_can_take_is_replaced_and_the_rest_goes_on():
    """Broken letters, NaN and endless numbers would otherwise end an attempt as if we had failed."""
    deep = []
    for _ in range(100):
        deep = [deep]
    numbers = [float("nan"), float("inf"), 10**5000, 1, 2.5, True, None]
    clean = plain({"text": "a\ud800b \U0001f600 \x00", "numbers": numbers, "deep": deep, "\udfff": 1})
    assert clean["text"] == "a\ufffdb \U0001f600 \x00"
    assert clean["numbers"] == [None, None, None, 1, 2.5, True, None]
    assert canonical_json(clean).encode()


@pytest.mark.parametrize("command", ["echo a\0b", "echo " + "x" * 200_000])
def test_a_command_that_the_system_cannot_take_is_refused(command):
    result = workspace_tool(None, "bash", {"command": command})
    assert result.is_error
    assert "Nothing was done" in result.content[0].text
