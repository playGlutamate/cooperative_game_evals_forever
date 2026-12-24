"""Why an attempt ended, told to the person. The attempts are made up here, and nothing is run."""

import asyncio
import dataclasses
import json

import pytest

from core import runner, story
from core.errors import UsageError
from core.harness import LONG, SHRANK, AgentRun, Eval
from core.replay import find_rollout
from core.rollouts import load_record
from core.runner import finish_rollout, model_contestant
from core.submissions import SUBMISSION
from core.tasks import find_task
from interfaces import AgentUsage
from playtester.agents.loop import Used

TASK = {"role": "user", "text": "Win."}


def says(text):
    return {"role": "assistant", "text": text}


def gets(text, *, bad=False):
    call = {"role": "assistant", "tool": "bash", "arguments": {"command": "ls"}}
    content = [{"type": "text", "text": text}]
    return [call, {"role": "tool", "tool": "bash", "arguments": {}, "is_error": bad, "content": content}]


@pytest.fixture
def told(tmp_path):
    """What stands below the result of a lost attempt with these events."""
    record = load_record(find_rollout("basic_play_test"))
    verdict = dataclasses.replace(record.verdict, passed=False)

    def after(*events, turns=2, status="completed"):
        lines = "".join(json.dumps(event) + "\n" for event in events)
        (tmp_path / "transcript.jsonl").write_text(lines, "utf-8")
        (tmp_path / SUBMISSION).touch()
        calls = sum(event["role"] == "tool" for event in events)
        lost = dataclasses.replace(
            record, verdict=verdict, status=status, agents=(AgentUsage(turns, calls, 9, 9),)
        )
        return finish_rollout(find_task("safe_till_dawn"), lost, tmp_path, post=False)

    return after


@pytest.mark.parametrize(
    "text",
    [
        '<tool_call>\n{"name": "bash", "arguments": {"command": "ls"}}\n</tool_call>',
        '```json\n{"name": "bash", "arguments": {"command": "ls"}}\n```',
        '{"name": "bash", "parameters": {"command": "ls"}}',
        '[TOOL_CALLS][{"name": "bash"}]',
        "<function=bash><parameter=command>ls</parameter></function>",
    ],
)
def test_a_call_written_as_text_is_pointed_out(told, text):
    assert "a tool call written as text" in told(TASK, *gets("a"), says(text))
    assert "a tool call written as text" in told(TASK, says(text), turns=1)


def test_a_model_that_only_talks_is_shown_with_its_last_words(told):
    text = told(TASK, *gets("a"), says("Now I will\nrepair\x1b[2J it."))
    assert "stopped by itself after 2 of 40 turns and 1 tool call." in text
    assert 'Its last words: "Now I will repair [2J it."' in text
    assert "NOTE" not in text
    assert "list starter" in text


def test_other_ends_have_other_words(told):
    assert "its last answer was empty" in told(TASK, *gets("a"))
    whole = told(TASK, *gets("a"), turns=40)
    assert "All 40 turns were used, with 1 tool call." in whole
    assert "NOTE" not in whole
    assert "The time was up after 2 of 40 turns" in told(TASK, *gets("a"), status="timeout")
    full = {"role": "harness", "text": "Stopped: the model's context is full."}
    assert "context was full after 2 of 40 turns" in told(TASK, *gets("a"), full)
    forgot = {"role": "harness", "text": SHRANK}
    assert "cut off the beginning" in told(TASK, *gets("a"), forgot, says("Done."))


def test_many_malformed_calls_are_counted(told):
    bad = gets("Nothing was done: `command` is missing.", bad=True)
    assert "3 of 4 tool calls were malformed" in told(TASK, *gets("a"), *bad, *bad, *bad, says("Done."))
    assert "were malformed" not in told(TASK, *gets("a"), *bad, says("Done."))


@pytest.mark.parametrize(
    ("counts", "noted"),
    [((LONG, LONG + 900, LONG + 900, 40), 1), ((LONG, LONG + 9), 0), ((10, 10, 10), 0), ((LONG, 0, 0), 0)],
)
def test_a_prompt_that_does_not_grow_is_noted_once(counts, noted):
    run = AgentRun()
    partner = Eval(run, [], None, checks=True)
    for count in counts:
        partner.used(Used(count, 1, written=1))
    assert [event["text"] for event in run.transcript] == [SHRANK] * noted
    assert run.turns == len(counts)


def test_reading_shows_every_step_and_no_codes_for_the_terminal():
    events = [TASK, *gets("\n".join(["\x1b[31mred", *map(str, range(50))])), says("Done.")]
    text = "\n".join(story.tell(events))
    assert "\x1b" not in text
    assert "[and 39 more lines]" in text
    assert [line for line in text.split("\n") if not line.startswith(" ")] == [
        "TASK", "CALLS bash", "GETS", "SAYS",
    ]  # fmt: skip
    assert "    49" in "\n".join(story.tell(events, whole=True))


def test_the_newest_attempt_of_your_own_is_found(tmp_path, monkeypatch):
    monkeypatch.setattr(story, "RUNS", tmp_path)
    with pytest.raises(UsageError, match="no attempt of your own"):
        story.find(None)
    assert story.find("basic_play_test").is_dir()  # a posted one
    posted = json.loads((find_rollout("basic_play_test") / "rollout.json").read_text("utf-8"))
    for name, when in (("b", "2026-01-01T00:00:00+00:00"), ("a", "2026-01-02T00:00:00+00:00")):
        (tmp_path / name / "rollout").mkdir(parents=True)
        body = json.dumps({**posted, "started_at": when})
        (tmp_path / name / "rollout" / "rollout.json").write_text(body, "utf-8")
    assert story.find(None) == story.find("basic_play_test") == tmp_path / "a" / "rollout"
    assert story.find(str(tmp_path / "b")) == tmp_path / "b" / "rollout"


def test_a_long_attempt_says_how_far_it_is(monkeypatch):
    async def slow(run, **_):
        run.turns, run.tool_calls = 3, 2
        await asyncio.sleep(0.3)

    async def leave(player):
        pass

    monkeypatch.setattr(runner, "load", lambda harness: slow)
    monkeypatch.setattr(runner, "_news", lambda: iter((0, 0.1, 60)))
    task, heard = find_task("safe_till_dawn"), []
    play = model_contestant(task.lineup(["openai:x"]), heard.append)
    done = asyncio.run(play(task, runner.Arena([], None, leave, None)))
    assert done.status == "completed"
    assert heard[-1] == "safe_till_dawn, 0.1 seconds: turn 3 of 40, 2 tool calls"
    assert len(heard) == 2
