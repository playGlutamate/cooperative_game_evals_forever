"""The page that shows an attempt. The attempt here is our own script, kept in a temporary folder."""

import json
import re
import sys
from itertools import pairwise
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
ENVIRONMENT = HERE.parent.parent / "environment"
FOLDERS = (ENVIRONMENT, HERE / "task" / "shared", HERE / "task" / "session", HERE / "task" / "verifier")
sys.path[:0] = [str(folder) for folder in (*FOLDERS, HERE)]

from two_walkers_session import Session  # noqa: E402
from two_walkers_verify import grade  # noqa: E402
from watch.page import page, page_of, story  # noqa: E402

from core import replay  # noqa: E402
from core.tasks import find_task  # noqa: E402
from interfaces import PlayerModel, RolloutRecord, ToolCall  # noqa: E402

SOLUTION = json.loads((HERE / "task" / "solution" / "actions.json").read_text(encoding="utf-8"))


def attempt(folder, entries):
    """What the runner writes for these calls, refused ones included."""
    session, transcripts = Session(), [[], []]
    for entry in entries:
        result = session.call(ToolCall.from_json(entry))
        transcripts[entry["player"]].append(
            {
                "role": "tool",
                "tool": entry["tool"],
                "arguments": entry["arguments"],
                "is_error": result.is_error,
            }
        )
    file = folder / "session.json"
    file.write_text(json.dumps(session.export()), encoding="utf-8")
    verdict = grade(file)
    file.unlink()
    for player, lines in enumerate(transcripts, 1):
        text = "".join(json.dumps(line) + "\n" for line in [{"role": "user", "text": "Go."}, *lines])
        (folder / f"transcript_player_{player}.jsonl").write_text(text, encoding="utf-8")
    task = find_task("two_walkers")
    record = RolloutRecord(
        run_id="run",
        task=task.id,
        task_version=task.version,
        task_hash=task.hash(),
        environment_version="0.1.0",
        model="scripted",
        effort="default",
        started_at="2026-01-01T00:00:00+00:00",
        duration_sec=1.0,
        status="completed",
        verdict=verdict,
        agents=(),
        final_messages=(),
        has_replay=False,
        players=(PlayerModel("one"), PlayerModel("two")),
    )
    (folder / "rollout.json").write_text(json.dumps(record.to_json()), encoding="utf-8")
    return session, verdict


def data_of(html):
    return json.loads(re.search(r'type="application/json">(.*?)</script>', html, re.DOTALL)[1])


def test_the_whole_run_is_shown_as_it_was(tmp_path):
    session, verdict = attempt(tmp_path, SOLUTION)
    data = data_of(page_of(tmp_path, "a note"))
    moments = data["moments"]
    assert (moments[0]["moment"], moments[-1]["moment"]) == ("start", "won")
    kinds = [m["moment"] for m in moments[1:-1]]
    assert kinds == ["speak", "keeper", "lookout", "blows"] * verdict.metrics["rounds"]
    said = [m["said"] for m in moments if m["moment"] in ("speak", "keeper")]
    log = [turn for n, turn in enumerate(session.export()["log"]) if n % 3 != 2]
    assert said == [turn["message"] for turn in log]
    assert moments[-1]["bark"] == verdict.metrics["bark_left"]
    assert moments[-1]["left"] == session.team.left
    assert all(m["bark"] >= after["bark"] for m, after in pairwise(moments))


@pytest.mark.parametrize("count", [0, 1, 2, 3, 40])
def test_an_attempt_that_stops_early_is_shown_too(tmp_path, count):
    attempt(tmp_path, SOLUTION[:count])
    assert data_of(page_of(tmp_path, ""))["moments"][-1]["moment"] == "playing"


def test_refused_calls_are_left_out(tmp_path):
    refused = {"player": 0, "tool": "speak", "arguments": {"message": "x" * 99}}
    early = {"player": 1, "tool": "play", "arguments": {"cards": []}}
    attempt(tmp_path, [refused, early, *SOLUTION])
    assert data_of(page_of(tmp_path, ""))["moments"][-1]["moment"] == "won"


def test_transcripts_that_do_not_fit_the_verdict_are_refused(tmp_path):
    attempt(tmp_path, SOLUTION)
    file = tmp_path / "transcript_player_2.jsonl"
    file.write_text("\n".join(file.read_text("utf-8").splitlines()[:-3]), encoding="utf-8")
    with pytest.raises(ValueError):
        page_of(tmp_path, "")


def test_words_of_a_player_cannot_become_part_of_the_page(tmp_path):
    evil = "</script><script>alert(1)</script>"
    html = page_of_first_word(tmp_path, evil)
    assert evil not in html and data_of(html)["moments"][1]["said"] == evil
    assert "Content-Security-Policy" in html and "src=" not in html.replace("default-src=", "")


def page_of_first_word(folder, word):
    first = {"player": 0, "tool": "speak", "arguments": {"message": word}}
    attempt(folder, [first, *SOLUTION[1:3]])
    return page_of(folder, word)


def test_replay_finds_the_page_for_the_folder_of_an_attempt(tmp_path, capsys):
    attempt(tmp_path, SOLUTION)
    assert replay.find_rollout(str(tmp_path)) == tmp_path
    script = replay.find_watcher(tmp_path)
    assert script == HERE / "watch" / "page.py"


def test_nothing_is_shown_of_an_empty_story():
    team, moments = story([[], []])
    assert team.round == 1 and [m["moment"] for m in moments] == ["start", "playing"]
    assert "<!--" not in page(moments, "").replace("<!doctype", "")
