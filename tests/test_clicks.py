import io
import json

import pytest
from PIL import Image

from core import clicks, replay
from core.rollouts import load_catalog
from interfaces import Action, Replay, ReplayStep, Status

PLACES = {"up": [10, 10], "far": [300, 300], "undo": [40, 800]}


def step(name, place, count, moves):
    return ReplayStep(Action(name, args={"click": place}), {"count": count, "moves": moves})


RECORDED = Replay(
    "someone/counter", "1.0.0", {"count": 0, "moves": 0},
    (step("undo", PLACES["undo"], 0, 1), step("up", PLACES["up"], 1, 2)), Status.PLAYING,
)  # fmt: skip


def say(text):
    return [{"role": "assistant", "text": text}]


def look(picture):
    return [{"role": "tool", "tool": "screenshot", "is_error": False, "content": [seen(picture)]}]


def seen(picture):
    return {"type": "image", "hash": picture}


def click(place, picture, *, refused=False):
    where = {"arguments": {"x": place[0], "y": place[1]}, "tool": "click"}
    content = [{"type": "text", "text": "no"}] if refused else [seen(picture)]
    return [
        {"role": "assistant", **where},
        {"role": "tool", **where, "is_error": refused, "content": content},
    ]


@pytest.fixture
def merged(tmp_path):
    def merge(*entries):
        log = tmp_path / "transcript.jsonl"
        log.write_text("".join(json.dumps(e) + "\n" for part in entries for e in part), encoding="utf-8")
        return clicks.with_every_click(RECORDED, log)

    return merge


def test_clicks_without_effect_come_from_the_log_with_what_the_agent_wrote(merged):
    shown = merged(
        look("a"), say("Is it there?"), click(PLACES["up"], "a"), click([900, 900], "", refused=True),
        click(PLACES["undo"], "a"), say("Again."), click(PLACES["up"], "b"),
    )  # fmt: skip
    assert [(s.action.name, s.message, s.state["count"]) for s in shown.steps] == [
        ("no effect", "Is it there?", 0),  # the same place does something later, when the screen changes
        ("undo, no effect", "", 0),
        ("up", "Again.", 1),
    ]


def test_a_log_that_tells_another_story_changes_nothing(merged, tmp_path):
    undo, up = click(PLACES["undo"], "a"), click(PLACES["up"], "b")
    assert len(merged(look("a"), undo, up).steps) == 2
    for entries in (
        (look("a"), undo),  # a click is missing
        (look("a"), undo, click(PLACES["far"], "b"), up),  # a change that the replay does not have
        (undo, up),  # nobody knows what the screen was before
        ([{"role": "tool"}],),
    ):
        assert merged(*entries) is RECORDED
    assert clicks.with_every_click(RECORDED, tmp_path / "none.jsonl") is RECORDED


def test_the_ring_is_where_the_click_was_and_buttons_have_none():
    out = io.BytesIO()
    Image.new("RGB", (384, 384)).save(out, "PNG")
    blank = out.getvalue()
    for name in ("up", clicks.NOTHING):
        with Image.open(io.BytesIO(clicks.ring(blank, [480, 192], name, 8))) as image:
            left, top, right, bottom = image.getbbox()
        assert abs((left + right) / 2 - 240) < 3 and abs((top + bottom) / 2 - 96) < 3, "half the size"
    assert clicks.ring(blank, [95, 816], "undo", 8) == blank


def test_a_gif_shows_a_click_that_worked_before_what_it_did():
    [attempt] = [a for a in load_catalog().rollouts if "play_visual-claude-haiku" in a.record.run_id]
    recorded, _ = replay.open_replay(attempt.path)
    with Image.open(io.BytesIO(replay.build_gif(recorded))) as image:
        assert image.n_frames == 1 + 25 + 1


def test_our_mouse_replays_show_as_many_clicks_as_the_grader_counted():
    played = [a for a in load_catalog().rollouts if a.record.task.endswith("/play_visual")]
    assert played
    for attempt in played:
        steps, metrics = replay.open_replay(attempt.path)[0].steps, attempt.record.verdict.metrics
        idle = sum(s.action.name.endswith(clicks.NOTHING) for s in steps)
        assert (len(steps), idle) == (metrics["clicks"], metrics["clicks_that_did_nothing"])
