"""Fast checks without Docker: the click mapping, what the agent sees and how click logs are graded."""

import base64
import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

TASK = Path(__file__).resolve().parent.parent / "task"
sys.path[:0] = [str(TASK), str(TASK.parents[2] / "environment")]


def _load_play_visual(role, name):
    spec = importlib.util.spec_from_file_location(f"play_visual_{name}", TASK / role / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


session = _load_play_visual("session", "session")
verify = _load_play_visual("verifier", "verify")
screen = sys.modules["play_visual_game"]

from carrot_count_sheep.env import CarrotCountSheepEnv  # noqa: E402
from carrot_count_sheep.render import TILE  # noqa: E402

from interfaces import Status, ToolCall  # noqa: E402

SOLUTION = [
    (e["arguments"]["x"], e["arguments"]["y"])
    for e in json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))
]
UNDO, RESTART = (96, 816), (272, 816)
FAR_AWAY = (700, 100)
# Pushes the wrong sheep into the pen.
LOSING = [
    (x * 96 + 48, y * 96 + 48) for x, y in [(2, 4), (1, 4), (1, 3), (2, 3), (3, 3), (3, 2), (4, 2), (4, 3)]
]


def _grade_play_visual(tmp_path, clicks):
    path = tmp_path / "session.json"
    path.write_text(json.dumps({"clicks": clicks}), encoding="utf-8")
    return verify.grade(path)


def test_solution_wins_and_replay_matches_the_environment(tmp_path):
    verdict, replay = _grade_play_visual(tmp_path, [FAR_AWAY, *SOLUTION])
    assert verdict.passed and verdict.reward == 1.0
    assert verdict.metrics["clicks_that_did_nothing"] == 1
    assert verdict.metrics["moves"] == len(SOLUTION)
    env = CarrotCountSheepEnv()
    env.reset()
    assert replay.initial_state == env.view()
    for step in replay.steps:
        env.step(step.action)
        assert step.state == env.view()
    assert replay.outcome is Status.WON


def test_layout_matches_the_renderer():
    game = screen.MouseGame()
    assert screen.TILE == TILE
    assert session.draw(game.env.view()).size == (screen.BOARD, screen.BOARD)


def test_undo_restart_and_blocked_moves_are_counted(tmp_path):
    up = SOLUTION[0]
    into_water = (240, 624)
    verdict, replay = _grade_play_visual(tmp_path, [into_water, up, UNDO, up, RESTART, UNDO])
    counted = {k: verdict.metrics[k] for k in ("clicks_that_did_nothing", "moves", "undos", "restarts")}
    assert counted == {"clicks_that_did_nothing": 2, "moves": 2, "undos": 1, "restarts": 1}
    assert replay.steps[-1].state["players"] == replay.initial_state["players"]


def test_partial_credit_stays_below_one(tmp_path):
    verdict, _ = _grade_play_visual(tmp_path, SOLUTION[:-1])
    assert not verdict.passed and verdict.reward == 0.75


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not json",
        "[]",
        "null",
        "[" * 90_000,
        '{"won": true}',
        '{"clicks": "abc"}',
        '{"clicks": [[1]]}',
        '{"clicks": [[1.5, 2]]}',
        '{"clicks": [[true, 2]]}',
        '{"clicks": [[-1, 2]]}',
        '{"clicks": [[768, 2]]}',
        json.dumps({"clicks": [FAR_AWAY] * 201}),
        json.dumps({"clicks": [*SOLUTION, FAR_AWAY]}),
        " " * 200_000,
    ],
)
def test_bad_logs_fail_without_crashing(tmp_path, text):
    path = tmp_path / "session.json"
    path.write_text(text, encoding="utf-8")
    verdict, replay = verify.grade(path)
    assert not verdict.passed and verdict.reward == 0.0 and replay is None


def test_missing_and_binary_logs_fail(tmp_path):
    path = tmp_path / "session.json"
    assert not verify.grade(path)[0].passed
    path.write_bytes(b"\xff\xfe\x00")
    assert not verify.grade(path)[0].passed


def test_agent_sees_only_an_image_and_the_budget():
    live = session.PlayVisualSession()
    result = live.call(ToolCall("click", {"x": FAR_AWAY[0], "y": FAR_AWAY[1]}))
    image, text = result.content
    assert Image.open(io.BytesIO(base64.b64decode(image.data_base64))).size == (768, 864)
    assert text.text == "Clicks left: 199"


def test_off_screen_clicks_are_errors_and_free():
    live = session.PlayVisualSession()
    for arguments in ({"x": 768, "y": 0}, {"x": 0, "y": 864}, {"x": "1", "y": 1}, {}):
        assert live.call(ToolCall("click", arguments)).is_error
    assert live.export() == {"clicks": []}


def test_budget_runs_out():
    live = session.PlayVisualSession()
    for _ in range(205):
        result = live.call(ToolCall("click", {"x": FAR_AWAY[0], "y": FAR_AWAY[1]}))
    assert result.content[1].text == "Clicks left: 0"
    assert len(live.export()["clicks"]) == 200


def test_restart_works_after_losing():
    game = screen.MouseGame()
    for click in LOSING:
        game.click(*click)
    assert game.env.status() is Status.LOST
    game.click(*RESTART)
    assert game.env.status() is Status.PLAYING
