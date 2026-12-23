"""The pages of attempts, made from reference solutions in a temporary folder. Nothing here is a rollout."""

import importlib
import json
import runpy
import sys
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1]
TASKS = WEB.parents[1] / "derived_tasks"
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from attempt_page import film_of  # noqa: E402

from interfaces import ToolCall  # noqa: E402

SESSIONS = {
    "first_night": ("night_session", "NightSession"),
    "down_to_the_roots": ("roots_session", "RootsSession"),
}


def told(page):
    return json.loads(page.split('id="attempt">', 1)[1].split("</script>", 1)[0])


def write(folder, task, metrics, seed, actions, transcript=()):
    verdict = {"passed": True, "summary": "a test", "checks": [], "metrics": metrics}
    record = {"task": f"playglutamate/deeproot/{task}", "model": "nobody", "verdict": verdict}
    (folder / "rollout.json").write_text(json.dumps(record), encoding="utf-8")
    replay = {"meta": {"run": {"seed": seed, "actions": actions}}}
    (folder / "replay.json").write_text(json.dumps(replay), encoding="utf-8")
    text = "".join(json.dumps(entry) + "\n" for entry in transcript)
    (folder / "transcript.jsonl").write_text(text, encoding="utf-8")


def page_of(task, folder):
    return runpy.run_path(str(TASKS / task / "watch" / "page.py"))["page_of"](folder, "nobody: a test")


@pytest.fixture(params=SESSIONS)
def played(request, tmp_path):
    """The reference solution of a task that is played by tools, with words before its first call."""
    task = request.param
    module, name = SESSIONS[task]
    runpy.run_path(str(TASKS / task / "watch" / "page.py"))  # puts the task on the path
    source = importlib.import_module(module)
    session = getattr(source, name)()
    transcript = [{"role": "user", "text": "secret"}, {"role": "assistant", "text": "</script><b>Hm"}]
    for entry in json.loads((TASKS / task / "task" / "solution" / "actions.json").read_text("utf-8")):
        result = session.call(ToolCall.from_json(entry))
        answer = {"is_error": result.is_error, "content": result.to_json()["content"]}
        transcript.append({"role": "tool", "tool": entry["tool"], "arguments": entry["arguments"], **answer})
    given = importlib.import_module("roots_rules").FIRST_DAY if task == "down_to_the_roots" else []
    steps = [{"name": name, "args": args} for name, args in [*given, *session.export()["steps"]]]
    return task, tmp_path, steps, transcript, len(given)


def test_every_call_stands_beside_its_steps(played):
    task, folder, steps, transcript, given = played
    write(folder, task, {}, 5, steps, transcript)
    page = page_of(task, folder)
    calls = told(page)["calls"]
    assert len(calls) == len(transcript) - 2
    frames = [call["frame"] for call in calls]
    assert frames == sorted(frames) and frames[-1] == len(steps) - given
    assert calls[0]["said"] == "</script><b>Hm" and "</script><b>Hm" not in page
    assert calls[-1]["answer"] == transcript[-1]["content"][0]["text"]
    assert "secret" not in page
    assert "<title>nobody: a test<" in page


def test_a_transcript_that_leads_elsewhere_is_refused(played):
    task, folder, steps, transcript, _ = played
    write(folder, task, {}, 5, steps[:-3] + [{"name": "eat", "args": {"item": "meat"}}] * 3, transcript)
    with pytest.raises(ValueError, match="do not lead"):
        page_of(task, folder)
    # The clock ran out in the middle of a call: steps without an answer are fine.
    write(folder, task, {}, 5, steps, transcript[:-1])
    assert len(told(page_of(task, folder))["calls"]) == len(transcript) - 3


@pytest.mark.parametrize(
    ("task", "players"),
    [("build_the_bot", 1), ("fix_the_bot", 1), ("night_bot", 1), ("two_bots_one_world", 2)],
)
def test_the_best_game_of_a_bot_stands_beside_all_its_games(task, players, tmp_path):
    step = {"name": "wait", "args": {}}
    actions = [step if players == 1 else [step] * players] * 20
    best = {"milestones": 0, "steps": 20, "status": "playing", "problem": "out of time"}
    games = [{**best, "steps": 30}, best, {**best, "steps": 21}]
    write(tmp_path, task, {"games": games}, 8, actions)
    data = told(page_of(task, tmp_path))
    assert (data["shown"], data["games"]) == (1, games)
    write(tmp_path, task, {"games": games[::2]}, 8, actions)
    with pytest.raises(ValueError, match="not the best"):
        page_of(task, tmp_path)


def test_a_film_can_begin_after_the_steps_that_everybody_is_given():
    film = film_of(5, [{"name": "wait", "args": {}}] * 12, given=10)
    assert [frame["step"] for frame in film["frames"]] == [10, 11, 12]
