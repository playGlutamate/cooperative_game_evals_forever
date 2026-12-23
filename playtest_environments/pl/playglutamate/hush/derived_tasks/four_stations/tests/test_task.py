"""Turn taking with the real `TurnTaker`, what each player is told, grading, and the README's claims."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import random
import sys
from itertools import combinations
from pathlib import Path

import pytest

from core.rollouts import check_replay
from core.runner import TurnTaker
from interfaces import ToolCall, ToolResult

HERE = Path(__file__).resolve().parent.parent
TASK = HERE / "task"
for folder in (HERE.parent.parent / "environment", TASK / "shared"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from hush import engine  # noqa: E402
from hush.env import THE_CAVE  # noqa: E402


def _load(path: Path):
    name = f"four_stations_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


live = _load(TASK / "session" / "hush_session.py")
verifier = _load(TASK / "verifier" / "hush_verify.py")
solver = _load(HERE / "solver" / "solver.py")
SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text())


def text_of(result: ToolResult) -> str:
    return "\n".join(c.text for c in result.content)


class AsyncSession:
    """What `TurnTaker` sees in production, without Docker."""

    def __init__(self) -> None:
        self.game = live.HushSession()

    async def call(self, call: ToolCall) -> ToolResult:
        await asyncio.sleep(0)
        return ToolResult.from_json(self.game.call(call).to_json())

    async def leave(self, player: int) -> None:
        self.game.leave(player)


def play(calls, *, stop_after=None):
    """Four separate agents over one TurnTaker. `stop_after[p]` makes player p leave after that many calls."""
    stop_after = stop_after or {}
    session = AsyncSession()
    seen: dict[int, list[str]] = {p: [] for p in range(4)}

    async def agent(turns: TurnTaker, player: int) -> None:
        mine = [c for c in calls if c["player"] == player][: stop_after.get(player)]
        if stop_after.get(player) != 0:
            seen[player].append(text_of(await turns.call(player, "wait_for_turn", {})))
        for call in mine:
            if "The dive is over" in seen[player][-1]:
                break
            seen[player].append(text_of(await turns.call(player, call["tool"], call["arguments"])))
        await turns.leave(player)

    async def everyone() -> None:
        turns = TurnTaker(session)
        async with asyncio.timeout(20), asyncio.TaskGroup() as group:
            for player in (3, 2, 1, 0):
                group.create_task(agent(turns, player))

    asyncio.run(everyone())
    return session.game, seen


def grade_log(tmp_path, data):
    path = tmp_path / "session.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return verifier.grade(path)


def assert_replay_resimulates(tmp_path, replay):
    file = tmp_path / "replay.json"
    file.write_text(json.dumps(replay.to_json()))
    checks = check_replay(file, "playglutamate/hush")
    assert all(c.passed and "SKIPPED" not in c.detail for c in checks), checks


def idle(rounds):
    orders = ("listen", "hold", "silent", "stay")
    return [
        {"player": p, "tool": "take_turn", "arguments": {"order": o, "message": f"from {p + 1}"}}
        for _ in range(rounds)
        for p, o in enumerate(orders)
    ]


def test_the_reference_crew_escapes_and_all_hear_it(tmp_path):
    game, seen = play(SOLUTION)
    assert all("Your team WON" in views[-1] for views in seen.values())
    verdict, replay = grade_log(tmp_path, game.export())
    assert verdict.passed and verdict.reward == 1.0
    assert (verdict.metrics["rounds"], verdict.metrics["pings"], verdict.metrics["decoys_fired"]) == (
        17,
        2,
        2,
    )
    assert verdict.metrics["bites"] == 0 and verdict.metrics["messages_per_player"] == [17] * 4
    assert_replay_resimulates(tmp_path, replay)


def test_the_page_shows_the_same_dive():
    log = play(SOLUTION)[0].export()["log"]
    demo = json.loads((HERE.parent.parent / "environment" / "web" / "demo.json").read_text())
    assert demo == [{k: e[k] for k in ("name", "args", "message")} for e in log]


def test_players_see_their_own_screen_and_every_message():
    _, seen = play(idle(2))
    assert [f"from {p}" in seen[3][0] for p in (1, 2, 3)] == [True] * 3
    assert [seen[0][1].count(f"from {p}") for p in (1, 2, 3, 4)] == [0, 1, 1, 1]
    owners = {"Hydrophone": 0, "Decoys left": 1, "Battery:": 2, "Porthole": 3}
    for words, owner in owners.items():
        assert [any(words in view for view in seen[p]) for p in range(4)] == [p == owner for p in range(4)]


@pytest.mark.parametrize("gone", [n for r in range(1, 5) for n in combinations(range(4), r)])
@pytest.mark.parametrize("calls", [0, 2])
def test_nobody_hangs_when_players_leave(tmp_path, gone, calls):
    game, seen = play(idle(engine.AIR), stop_after=dict.fromkeys(gone, calls))
    assert all("the air ran out" in seen[p][-1] for p in range(4) if p not in gone)
    verdict, replay = grade_log(tmp_path, game.export())
    assert not verdict.passed and verdict.reward == 0.0 and "Invalid" not in verdict.summary
    assert verdict.metrics["players_left_early"] == [p + 1 for p in gone]
    assert_replay_resimulates(tmp_path, replay)


def test_bad_calls_do_nothing():
    game = live.HushSession()
    early = game.call(ToolCall("take_turn", {"order": "stay", "message": "me first"}, 3))
    assert early.is_error and early.follow_up == "wait_for_turn"
    assert game.call(ToolCall("wait_for_turn", {}, 1)).wait
    good = {"order": "listen", "message": "hi"}
    for bad in (
        {}, {"order": "listen"}, {"message": "hi"}, {**good, "order": "ping"}, {**good, "order": "sprint"},
        {**good, "order": ["listen"]}, {**good, "message": "  "}, {**good, "message": "x" * 401},
        {**good, "message": 5},
    ):  # fmt: skip
        assert game.call(ToolCall("take_turn", bad, 0)).is_error
    assert game.call(ToolCall("ping", {}, 1)).is_error
    assert game.call(ToolCall("fly", {}, 0)).is_error
    assert game.call(ToolCall("wait_for_turn", {}, 9)).is_error
    assert game.export() == {"log": []}
    assert not game.call(ToolCall("ping", {}, 0)).is_error
    assert game.call(ToolCall("ping", {}, 0)).is_error


def test_each_diver_earns_a_part_but_never_a_pass(tmp_path):
    before_the_exit = SOLUTION[:-4]
    game, _ = play(before_the_exit)
    verdict, _ = grade_log(tmp_path, game.export())
    assert not verdict.passed and verdict.reward == pytest.approx(0.6)


def test_verifier_rejects_logs_that_break_the_rules(tmp_path):
    good = play(SOLUTION)[0].export()["log"]
    assert grade_log(tmp_path, {"log": good})[0].passed
    steer = next(i for i, e in enumerate(good) if e["name"] == "steer")

    def changed(index, **values):
        return {"log": [{**e, **values} if i == index else e for i, e in enumerate(good)]}

    bad_logs = [
        "", "nope", "[" * 100_000, [], {}, {"log": 3}, {"log": [3]}, {"log": [{}]},
        {"log": good[:1] + good[2:]}, {"log": [*good, good[0]]},
        changed(0, player=True), changed(0, player=9), changed(0, name="steer"), changed(0, message=None),
        changed(0, message="x" * 401), changed(0, idle=1), changed(0, idle=True), changed(steer, idle=True),
        changed(steer, args={"course": ["right"] * 9}), changed(steer, args={"course": 5}),
        changed(steer, args=3),
    ]  # fmt: skip
    for bad in bad_logs:
        verdict, _ = grade_log(tmp_path, bad)
        assert not verdict.passed and verdict.reward == 0.0 and "Invalid" in verdict.summary, bad
    assert not verifier.grade(tmp_path / "missing.json")[0].passed
    assert not grade_log(tmp_path, {"log": []})[0].passed


def test_random_crews_never_break_the_game(tmp_path):
    """Whatever a crew does, the dive ends normally and the verifier agrees with the session."""
    moves = (*engine.DIRECTIONS, "right", "down")
    for seed in range(150):
        rng = random.Random(seed)
        game = live.HushSession()
        while not game._finished:
            player = game._current
            if player == 0 and rng.random() < 0.3:
                game.call(ToolCall("ping", {}, 0))
            order = {
                0: "listen",
                1: rng.choice(["hold", "hold", "decoy_left", "decoy_right", "decoy_up"]),
                2: rng.choice(["silent", "cruise", "sprint"]),
                3: " ".join(rng.choices(moves, k=rng.randint(1, 5))) if rng.random() < 0.7 else "stay",
            }[player]
            message = {"message": "\ud800 hi" if seed == 0 else "hi"}
            if game.call(ToolCall("take_turn", {"order": order, **message}, player)).is_error:
                fallback = {1: "hold", 2: "silent", 3: "stay"}[player]
                game.call(ToolCall("take_turn", {"order": fallback, **message}, player))
        verdict, _ = grade_log(tmp_path, game.export())
        assert "Invalid" not in verdict.summary and verdict.passed == (
            game._dive.outcome is engine.Outcome.WON
        )


def test_the_verifier_can_write_any_message(tmp_path, monkeypatch):
    log = play(SOLUTION)[0].export()["log"]
    log[0]["message"] = "hi \ud800"
    (tmp_path / "session.json").write_text(json.dumps({"log": log}))
    monkeypatch.setattr(verifier, "SUBMISSION", tmp_path / "session.json")
    monkeypatch.setattr(verifier, "OUTPUT", tmp_path)
    verifier.main()
    assert json.loads((tmp_path / "verdict.json").read_text())["passed"]
    assert json.loads((tmp_path / "replay.json").read_text())["outcome"] == "won"


def test_instructions_match_the_engine():
    text = " ".join((TASK / "instruction.md").read_text().split())
    for gear, spec in engine.GEARS.items():
        assert f"| `{gear.value}` | {spec.steps} | {spec.loudness} | {spec.battery} |" in text
    assert f"**{engine.AIR} rounds of air** and {engine.BATTERY} battery" in text
    assert f"ping {engine.PING_LOUDNESS}, winch {engine.WINCH_LOUDNESS}" in text
    assert f"decoy {engine.DECOY_LOUDNESS}, bump {engine.BUMP_LOUDNESS}" in text
    assert f"at most {engine.DECOY_RANGE} cells" in text and f"You have {engine.DECOYS}" in text
    assert (
        f"up to {engine.BEAST_SPEED} steps a round" in text and f"up to {engine.BEAST_STROLL} steps" in text
    )
    assert (
        f"chews for {engine.STUNNED_ROUNDS} rounds" in text
        and f"up to {live.MESSAGE_LIMIT} characters" in text
    )


def test_without_decoys_nobody_gets_home_unbitten():
    assert solver.shortest_win(engine.load_level(THE_CAVE), solver.Limits(decoys=False, hull=1)) is None


def test_a_bite_can_replace_the_decoys():
    assert len(solver.shortest_win(engine.load_level(THE_CAVE), solver.Limits(decoys=False))) == 16
