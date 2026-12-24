"""The page with all playtests of a plan. No model is asked."""

import json
from pathlib import Path

import pytest

from playtester import cli
from playtester.history import Kept
from playtester.status import findings_of

PLAN = """\
history = "kept"
[[playtest]]
game = "playtester.examples.lantern:Lantern"
name = "cave <1>"
agents = ["random"]
max_actions = 3
[[playtest]]
game = "playtester.examples.lantern:Lantern"
name = "never"
agents = ["random"]
"""


def _run(number: int, *findings: dict[str, str], **more: object) -> Kept:
    words: dict = {
        "name": "cave", "run": f"run-{number}", "began": f"2026-01-0{number}T00:00:00Z", "game": "Lantern",
        "mode": "single", "agents": ("m",), "seed": 1, "commit": "", "labels": {}, "container": "",
        "whole": True, "status": "won", "numbers": {}, "scores": {}, "judge": "", "findings": findings,
        "seconds": 1.0, "cost": 0.0,
    }  # fmt: skip
    return Kept(**(words | more))


def _found(kind: str, title: str, detail: str = "", basis: str = "said") -> dict[str, str]:
    return {"kind": kind, "basis": basis, "title": title, "detail": detail}


def test_a_finding_is_followed_over_all_runs() -> None:
    door = _found("confusing", "The red door", "I cannot open the red door")
    again = _found("confusing", "Red door", "The red door does not open")
    crash = _found("crash", "KeyError", "KeyError: 'plank 3'", "measured")
    runs = [_run(1, door, crash), _run(2, again), _run(3, whole=False), _run(4)]
    first, second = findings_of(runs)
    assert (first.title, first.seen, first.first[:10], first.last[:10]) == (
        "Red door", 2, "2026-01-01", "2026-01-02",
    )  # fmt: skip
    assert first.since == 1  # A run that broke off does not show that it is gone.
    assert (second.kind, second.seen, second.since) == ("crash", 1, 2)
    assert findings_of(runs[:1])[1].id == first.id
    assert findings_of([*runs, _run(5, crash)])[0].since == 0  # It is back.


def test_the_page_and_the_same_for_a_program(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "plan.toml").write_text(PLAN)
    assert cli.run(["schedule", "plan.toml", "--agent", "random"]) == 0
    for kept in (tmp_path / "kept").glob("never/*.json"):
        kept.unlink()
    capsys.readouterr()
    assert cli.run(["status", "plan.toml"]) == 0
    assert "1 of 2 ready" in capsys.readouterr().out
    page = (tmp_path / "kept" / "status.html").read_text(encoding="utf-8")
    assert "1 of 2 ready" in page and "never played" in page and "0 of 1 plays" in page
    assert "cave &lt;1&gt;" in page and "cave <1>" not in page
    assert "<script" not in page and "http://" not in page and "https://" not in page
    assert cli.run(["status", "plan.toml", "--json"]) == 0
    cave, never = json.loads(capsys.readouterr().out)
    assert (cave["state"], never["state"]) == ("ready", "never played")
    assert cave["history"][0]["numbers"]["actions"] == 3


def test_a_line_where_the_numbers_cannot_be_compared() -> None:
    from playtester.status import _history

    same = [_run(1, judge="a", scores={"clarity": 0.5}), _run(2, judge="a", scores={"clarity": 0.7})]
    assert "class=soft" not in _history(same) and 'class="other"' not in _history(same)
    assert _history([*same, _run(3, judge="b", scores={"clarity": 0.2})]).count('class="other"') == 1
    swapped = _history([same[0], _run(2, judge="a", scores={"clarity": 0.7}, answered_by=("n",))])
    assert "m (answered by n)" in swapped and swapped.count('class="other"') == 1
