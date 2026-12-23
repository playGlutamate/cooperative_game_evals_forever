"""Fast checks without Docker: the session, what it tells the agent, and how button logs are graded."""

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
TWIN = TASK.parents[1] / "play_from_images" / "task"
sys.path[:0] = [str(TASK / "shared"), str(TASK.parents[2] / "environment")]

import one_battle  # noqa: E402
from dendrology_battle.emulator import library_path  # noqa: E402

if not library_path().is_file() and not os.environ.get("CI"):
    pytest.skip("build the emulator first", allow_module_level=True)


def _load(role, name):
    spec = importlib.util.spec_from_file_location(f"play_with_state_{name}", TASK / role / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


session = _load("session", "state_session")
replay_battle = _load("verifier", "replay_battle")

from interfaces import Status, ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))
WIN = [button for entry in SOLUTION for button in entry["arguments"]["buttons"]]
BUDGET = one_battle.PRESS_BUDGET


def press(live, *buttons):
    return live.call(ToolCall("press", {"buttons": list(buttons)}))


def read(result):
    """The state and the note below it."""
    state, note = result.content[0].text.rsplit("\n\n", 1)
    return json.loads(state), note


def graded(tmp_path, data):
    path = tmp_path / "session.json"
    path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return replay_battle.grade(path)


def test_the_solution_wins_and_makes_a_watchable_replay(tmp_path):
    live = session.StateSession()
    for entry in SOLUTION:
        result = live.call(ToolCall.from_json(entry))
        assert read(result)[1].startswith(f"Pressed {len(entry['arguments']['buttons'])} of")
    assert read(result)[0]["status"] == "won"
    assert live.export() == {"buttons": WIN}
    verdict, replay, pictures = graded(tmp_path, live.export())
    assert verdict.passed and verdict.reward == 1.0 and replay.outcome is Status.WON
    states = [name for name in pictures if "_" not in name]
    assert states == [f"{number:04}.png" for number in range(len(WIN) + 1)]
    assert len(pictures) > 5 * len(states)
    assert all(png.startswith(b"\x89PNG") for png in pictures.values())


def test_pressing_only_a_loses(tmp_path):
    live = session.StateSession()
    while read(result := press(live, "a", "a"))[0]["status"] == "playing":
        pass
    assert read(result)[0]["status"] == "lost"
    before = live.export()["buttons"][:]
    assert "the game was over" in read(press(live, "a"))[1]
    assert live.export() == {"buttons": before}
    verdict, replay, _ = graded(tmp_path, live.export())
    assert not verdict.passed and 0 < verdict.reward < 0.5 and replay.outcome is Status.LOST


def test_a_list_stops_when_a_new_turn_begins():
    live = session.StateSession()
    state, note = read(press(live, *["a"] * 10))
    assert (state["turn"], state["menu"]["name"]) == (1, "commands")
    assert note == (
        "Pressed 2 of 10. Left out 8, because the game had moved on to a new choice.\n"
        f"Presses left: {BUDGET - 2} of {BUDGET}."
    )
    assert live.export() == {"buttons": ["a", "a"]}


def test_the_budget_runs_out(tmp_path):
    live = session.StateSession()
    for _ in range(BUDGET // 10 + 1):
        result = press(live, *["b"] * 10)
    assert "you had no presses left" in read(result)[1]
    assert len(live.export()["buttons"]) == BUDGET
    assert not graded(tmp_path, live.export())[0].passed


@pytest.mark.parametrize(
    "buttons", [None, "a", [], ["a"] * 11, ["a", "start"], ["select"], [["a"]], [{}], [1], {"a": 1}]
)
def test_bad_arguments_press_nothing(buttons):
    live = session.StateSession()
    result = live.call(ToolCall("press", {"buttons": buttons}))
    assert result.is_error and result.content[0].text.startswith("Nothing was pressed")
    assert live.export() == {"buttons": []}


def test_reading_the_state_changes_nothing():
    live = session.StateSession()
    assert live.call(ToolCall("state")).content == live.call(ToolCall("state")).content
    assert live.export() == {"buttons": []}


def test_nothing_the_agent_reads_explains_a_rule():
    live = session.StateSession()
    words = [(TASK / "instruction.md").read_text(encoding="utf-8")]
    words.append(json.dumps([tool.to_json() for tool in live.tools()]))
    words += [read(live.call(ToolCall.from_json(entry)))[1] for entry in SOLUTION]
    words += [result.content[0].text for result in (press(live, "x"), live.call(ToolCall("x")))]
    hints = r"\b(root\w*|sap|drops?|water|big|announc\w*|project\w*|preview\w*|bars?|loss|0x\w+|seed|rom)\b"
    assert not re.search(hints, "\n".join(words), re.IGNORECASE)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff\x00 garbage",
        b"[" * 90_000,
        b"9" * 10_000,
        b" " * 2_000_000,
        [],
        {},
        {"passed": True, "status": "won"},
        {"buttons": "a"},
        {"buttons": [{"name": "a"}, ["a"], None]},
        {"buttons": ["start"]},
        {"buttons": [*WIN, "a"]},
        {"buttons": ["select"] * BUDGET + WIN},
    ],
)
def test_invalid_logs_fail_without_crashing(tmp_path, data):
    verdict, replay, pictures = graded(tmp_path, data)
    assert not verdict.passed and verdict.reward == 0.0 and replay is None and not pictures


def test_missing_truncated_and_changed_logs_fail(tmp_path):
    assert not replay_battle.grade(tmp_path / "session.json")[0].passed
    assert graded(tmp_path, {"buttons": []})[0].reward == 0.0
    whole = json.dumps({"buttons": WIN}).encode()
    assert not graded(tmp_path, whole[:-5])[0].passed
    verdict, replay, _ = graded(tmp_path, {"buttons": WIN[:-1], "status": "won"})
    assert not verdict.passed and 0 < verdict.reward < 0.5 and replay.outcome is Status.PLAYING


def test_another_rom_is_refused(tmp_path, monkeypatch):
    other = tmp_path / "rom.sha256"
    other.write_text("0" * 64, encoding="utf-8")
    monkeypatch.setattr(one_battle, "ROM_SHA256", other)
    with pytest.raises(RuntimeError, match="not the ROM"):
        one_battle.OneBattle()


@pytest.mark.parametrize(
    "file",
    ["shared/one_battle.py", "shared/rom.sha256", "verifier/replay_battle.py", "solution/actions.json"],
)
def test_the_twin_task_has_the_same_battle(file):
    """Each task folder is hashed on its own, so the two keep their own copies."""
    assert (TASK / file).read_bytes() == (TWIN / file).read_bytes()
