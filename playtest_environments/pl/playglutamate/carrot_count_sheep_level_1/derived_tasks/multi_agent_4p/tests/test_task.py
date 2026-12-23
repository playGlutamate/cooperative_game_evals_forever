"""Turn taking with the real `TurnTaker`, grading, and the claims the README makes about the puzzle."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from itertools import combinations
from pathlib import Path

import pytest

from core.rollouts import check_replay
from core.runner import TurnTaker
from interfaces import Replay, ToolCall, ToolResult

COOP = Path(__file__).resolve().parent.parent
TASK = COOP / "task"
for folder in (COOP.parent.parent / "environment", TASK / "shared"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


def _load_coop(path: Path):
    name = f"multi_agent_4p_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


rules = _load_coop(TASK / "shared" / "coop_rules.py")
live = _load_coop(TASK / "session" / "coop_session.py")
verifier = _load_coop(TASK / "verifier" / "coop_verify.py")
solver = _load_coop(COOP / "solver" / "solver.py")

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text())


class AsyncCoopSession:
    """What `TurnTaker` sees in production, without Docker."""

    def __init__(self) -> None:
        self.game = live.CoopSession()

    async def call(self, call: ToolCall) -> ToolResult:
        await asyncio.sleep(0)
        return ToolResult.from_json(self.game.call(call).to_json())

    async def leave(self, player: int) -> None:
        self.game.leave(player)


def assert_replay_resimulates(tmp_path, replay):
    file = tmp_path / "replay.json"
    file.write_text(json.dumps(replay.to_json()))
    checks = check_replay(file, "playglutamate/carrot_count_sheep_level_1")
    assert all(c.passed and "SKIPPED" not in c.detail for c in checks), checks


def text_of(result: ToolResult) -> str:
    return "\n".join(c.text for c in result.content)


def play(moves, *, stop_after=None):
    """Four isolated agents over one TurnTaker. `stop_after[p]` makes player p leave after that many turns."""
    stop_after = stop_after or {}
    session = AsyncCoopSession()
    seen: dict[int, list[str]] = {p: [] for p in range(4)}

    async def agent(turns: TurnTaker, player: int) -> None:
        mine = [m for i, m in enumerate(moves) if i % 4 == player][: stop_after.get(player)]
        if stop_after.get(player) != 0:
            seen[player].append(text_of(await turns.call(player, "wait_for_turn", {})))
        for direction in mine:
            if "The game is over" in seen[player][-1]:
                break
            arguments = {"direction": direction, "message": f"from {player + 1}"}
            seen[player].append(text_of(await turns.call(player, "take_turn", arguments)))
        await turns.leave(player)

    async def everyone() -> None:
        turns = TurnTaker(session)
        async with asyncio.timeout(10), asyncio.TaskGroup() as group:
            for player in (3, 2, 1, 0):
                group.create_task(agent(turns, player))

    asyncio.run(everyone())
    return session.game, seen


def grade_log(tmp_path, data):
    path = tmp_path / "session.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return verifier.grade(path)


WINNING = [entry["arguments"]["direction"] for entry in SOLUTION]


def test_four_agents_win_and_all_hear_the_result(tmp_path):
    game, seen = play(WINNING)
    assert all("Your team WON after 18 moves" in views[-1] for views in seen.values())
    verdict, replay = grade_log(tmp_path, game.export())
    assert verdict.passed and verdict.reward == 1.0
    assert verdict.metrics["messages_per_player"] == [5, 5, 4, 4]
    assert verdict.metrics["players_left_early"] == []
    assert_replay_resimulates(tmp_path, replay)
    again = Replay.from_json(replay.to_json())
    assert [s.action.player for s in again.steps] == [i % 4 for i in range(18)]
    assert again.steps[1].message == "from 2" and again.outcome.value == "won"


def test_messages_reach_everyone_exactly_once():
    _, seen = play(WINNING)
    assert "nothing yet" in seen[0][0]
    assert [f"from {p}" in seen[3][0] for p in (1, 2, 3)] == [True] * 3
    assert [seen[0][1].count(f"from {p}") for p in (1, 2, 3, 4)] == [0, 1, 1, 1]


@pytest.mark.parametrize("gone", [n for r in range(1, 5) for n in combinations(range(4), r)])
@pytest.mark.parametrize("turns", [0, 1, 2])
def test_nobody_hangs_when_players_leave(tmp_path, gone, turns):
    game, seen = play(["up"] * 18, stop_after=dict.fromkeys(gone, turns))
    assert len(game.export()["log"]) == rules.BUDGET
    assert all("The game is over" in seen[p][-1] for p in range(4) if p not in gone)
    verdict, replay = grade_log(tmp_path, game.export())
    assert not verdict.passed and "Invalid" not in verdict.summary
    assert_replay_resimulates(tmp_path, replay)
    assert verdict.metrics["moves_used"] == 18
    assert verdict.metrics["passed_turns"] == 18 - len(replay.steps) > 0
    assert verdict.metrics["players_left_early"] == [p + 1 for p in gone]


def test_leaving_after_the_end_changes_nothing():
    game, _ = play(WINNING)
    before = json.dumps(game.export())
    game.leave(0)
    assert json.dumps(game.export()) == before


def test_out_of_turn_and_bad_calls_use_no_move():
    game = live.CoopSession()
    early = game.call(ToolCall("take_turn", {"direction": "up", "message": "me first"}, 2))
    assert early.is_error and early.follow_up == "wait_for_turn" and not early.wait
    assert game.call(ToolCall("wait_for_turn", {}, 1)).wait
    good = {"direction": "up", "message": "hi"}
    for bad in (
        {"message": "x"}, {"direction": "up"}, {**good, "direction": "pass"}, {**good, "direction": ["up"]},
        {**good, "message": "  "}, {**good, "message": "x" * 601}, {**good, "message": 5},
    ):  # fmt: skip
        assert game.call(ToolCall("take_turn", bad, 0)).is_error
    assert game.call(ToolCall("undo", {}, 0)).is_error
    assert game.call(ToolCall("wait_for_turn", {}, 9)).is_error
    assert game.export() == {"log": []}


def test_a_wrong_sheep_ends_the_game_for_everyone(tmp_path):
    # C3 pushes S2 down to the pen's row while C2 waits; C2 then pens it before S3.
    moves = [
        "left",
        "right",
        "left",
        "up",
        "left",
        "right",
        "down",
        "up",
        "up",
        "right",
        "down",
        "up",
        "up",
        "left",
    ]
    game, seen = play(moves + ["up"] * 4)
    assert all("wrong sheep" in views[-1] for views in seen.values())
    verdict, replay = grade_log(tmp_path, game.export())
    assert not verdict.passed and verdict.reward == 0.0 and replay.outcome.value == "lost"
    assert len(replay.steps) == 14
    assert_replay_resimulates(tmp_path, replay)


def test_partial_reward_stays_below_one(tmp_path):
    game, _ = play([*WINNING[:17], "up"])
    verdict, _ = grade_log(tmp_path, game.export())
    assert not verdict.passed and verdict.reward == 0.75


def _entries():
    return [{"player": e["player"], **e["arguments"]} for e in SOLUTION]


def test_verifier_rejects_logs_that_break_the_rules(tmp_path):
    good = _entries()
    assert grade_log(tmp_path, {"log": good})[0].passed
    skipped_turn = good[:1] + good[2:]
    returned = [{**good[0], "direction": "pass"}, *good[1:]]
    too_long = [{"player": i % 4, "direction": "up", "message": ""} for i in range(19)]
    bad_logs = [
        "", "nope", "[" * 100_000, [], {}, {"log": 3}, {"log": [3]}, {"log": [{}]},
        {"log": skipped_turn}, {"log": returned}, {"log": [*good, good[2]]}, {"log": too_long},
        {"log": [{**good[0], "player": True}]}, {"log": [{**good[0], "player": 0.0}]},
        {"log": [{**good[0], "direction": "restart"}]}, {"log": [{**good[0], "direction": {}}]},
        {"log": [{**good[0], "message": None}]},
    ]  # fmt: skip
    for bad in bad_logs:
        verdict, _ = grade_log(tmp_path, bad)
        assert not verdict.passed and verdict.reward == 0.0 and "Invalid" in verdict.summary
    assert not verifier.grade(tmp_path / "missing.json")[0].passed
    assert not grade_log(tmp_path, {"log": []})[0].passed


def test_instructions_match_the_game():
    text = (TASK / "instruction.md").read_text()
    start = rules.load_start()
    assert rules.board_text(start).split("\n\n")[0] in text
    assert f"{rules.BUDGET} moves in total" in text and f"up to {rules.MESSAGE_LIMIT} characters" in text
    for player, (x, y) in enumerate(start.players):
        assert f"| {player + 1} | C{player + 1} | {rules.COLOURS[player]} | ({x},{y}) |" in text


def test_only_the_carrots_differ_from_level_1():
    from carrot_count_sheep.env import LEVEL_1

    level, start = solver.load_start(), rules.parse_level(LEVEL_1.read_text())
    assert (level.grid, level.sheep, level.players[0]) == (start.grid, start.sheep, start.players[0])


def test_seats_go_counter_clockwise_on_screen():
    """With y growing downward, a counter-clockwise loop has a negative signed area."""
    seats = rules.load_start().players
    loop = zip(seats, (*seats[1:], seats[0]), strict=True)
    assert sum(ax * by - bx * ay for (ax, ay), (bx, by) in loop) < 0


def test_no_team_of_three_can_win_within_the_budget():
    """Three workers cannot win even if the fourth may walk anywhere or stay put for free."""
    start = rules.load_start()
    for team in combinations(range(4), 3):
        assert solver.shortest_win(start, rules.BUDGET, frozenset(team)) is None


def test_the_budget_is_the_exact_optimum():
    start = rules.load_start()
    assert solver.shortest_win(start, rules.BUDGET - 1) is None
    assert len(solver.shortest_win(start, rules.BUDGET)) == rules.BUDGET
