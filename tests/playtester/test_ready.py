"""Results that stay in the game's repository, and the gates that read them. No model is asked."""

import dataclasses
import json
import subprocess
from pathlib import Path

import pytest

from playtester import Playtest, cli, ready, schedule
from playtester.errors import PlaytesterError
from playtester.examples.lantern import Lantern
from playtester.gates import GatesError, read_gates
from playtester.history import Kept, _without_paths, commit_of, read
from playtester.report.write import write_report
from playtester.scheduler import ScheduleError, read_plan

LANTERN = "playtester.examples.lantern:Lantern"
PLAN = f"""\
history = "kept"
[gates]
plays = 2
at_most = {{ confusion = 0.4 }}
[[playtest]]
game = "{LANTERN}"
name = "cave"
agents = ["random"]
runs = 2
max_actions = 4
labels = {{ level = "1" }}
gates = {{ at_most = {{ longest_quiet = 90 }} }}
"""


@pytest.fixture(autouse=True)
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _kept(here: Path, number: int, **more: object) -> None:
    """A result by hand, so that the gates can be tried with numbers that random players never give."""
    one = Kept(
        name="cave", run=f"run-{number}", began=f"2026-01-0{number}T00:00:00Z", game="Lantern", mode="single",
        agents=("m",), seed=1, commit="", labels={}, container="", whole=True, status="won",
        numbers={"enjoyment": 0.6}, scores={}, judge="", findings=(), seconds=1.0, cost=0.0,
    )  # fmt: skip
    folder = here / "kept" / "cave"
    folder.mkdir(parents=True, exist_ok=True)
    value = {"schema": "playtester-kept/1", **dataclasses.asdict(dataclasses.replace(one, **more))}
    (folder / f"run-{number}.json").write_text(json.dumps(value))


def _missing(**gates: object) -> tuple[str, ...]:
    (found,) = ready([Playtest(LANTERN, name="cave", agents="m", gates=gates)], "kept")
    assert found.ready is not bool(found.missing)
    return found.missing


def test_a_plan_keeps_its_results_and_says_what_is_missing(here: Path, capsys) -> None:
    (here / "plan.toml").write_text(PLAN)
    assert cli.run(["ready", "plan.toml"]) == 1
    assert "0 of 2 plays" in capsys.readouterr().out
    assert cli.run(["schedule", "plan.toml"]) == 0
    first, second = read(here / "kept", "cave")
    assert first.whole and first.labels == {"level": "1"} and first.numbers["actions"] == 4
    assert (first.seed, second.seed) != (None, None) and first.run != second.run
    capsys.readouterr()
    assert cli.run(["ready", "plan.toml", "--json"]) == 1
    (row,) = json.loads(capsys.readouterr().out)
    # Random players feel nothing, and what is not known never passes. The other number does.
    assert row["missing"] == ["confusion: known for 0 of 2 plays, and it must be at most 0.4"]
    (here / "plan.toml").write_text(PLAN.replace("confusion = 0.4", ""))
    assert cli.run(["ready", "plan.toml"]) == 0
    assert "1 of 1 are ready" in capsys.readouterr().out


def test_other_players_and_broken_runs_do_not_count(here: Path) -> None:
    _kept(here, 1, agents=("random",))
    _kept(here, 2, whole=False)
    assert _missing() == ("0 of 1 plays",)
    _kept(here, 3)
    assert _missing() == ()


def test_only_the_newest_plays_are_looked_at(here: Path) -> None:
    crash = {"kind": "crash", "basis": "measured", "title": "KeyError", "detail": ""}
    _kept(here, 1, findings=(crash,), status="lost")
    _kept(here, 2, scores={"clarity": 0.4})
    assert _missing() == ()
    assert _missing(plays=2, wins=2) == ("won 1 of 2 plays, and 2 must be", "crash: KeyError")
    assert _missing(at_least={"clarity": 0.5}) == ("clarity: 0.40, and it must be at least 0.5",)
    assert _missing(at_least={"enjoyment": 0.6}, at_most={"clarity": 0.4}) == ()
    # One of the two was not judged.
    assert "known for 1 of 2" in _missing(plays=2, without=[], at_least={"clarity": 0.1})[0]


def test_a_later_report_brings_the_result_up_to_date(here: Path) -> None:
    (result,) = schedule([Playtest(Lantern, agents="random", max_actions=2)], history="kept")
    (before,) = read(here / "kept", result.name)
    assert before.scores == {}
    taste = {
        "schema": "playtester-taste/1", "judge_model": "somebody", "summary": "", "moments": [], "dropped": 0,
        "verdicts": [{"criterion": "clarity", "score": 0.7, "why": "", "moments": []}],
    }  # fmt: skip
    (result.path / "taste.json").write_text(json.dumps(taste))
    write_report(result.path)
    (after,) = read(here / "kept", result.name)
    assert after == dataclasses.replace(before, scores={"clarity": 0.7}, judge="somebody")
    next((here / "kept").glob("*/*.json")).unlink()
    write_report(result.path)
    assert read(here / "kept", result.name) == []  # Who deleted it does not want it back.


def test_nothing_about_the_machine_is_kept(here: Path) -> None:
    (here / "playtester_game.py").write_text(
        "class Moon:\n    actions = [{'name': 'wait'}]\n    def reset(self): pass\n"
        "    def act(self, name, arguments): raise KeyError(__file__)\n"
        "    def observe(self): return 'x'\n"
    )
    (here / "playtester.toml").write_text('[game]\npython = "playtester_game:Moon"\n')
    schedule([Playtest(".", agents="random", max_actions=2, name="moon")], history="kept")
    (path,) = (here / "kept" / "moon").glob("*.json")
    text = path.read_text()
    assert "KeyError" in text and str(here) not in text
    assert (
        _without_paths('File "/usr/lib/python3/json/decoder.py", line 3', here) == 'File "decoder.py", line 3'
    )


def test_the_commit_of_the_game_but_not_of_its_results(here: Path) -> None:
    def git(*words: str) -> None:
        who = ["-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *who, *words], check=True, capture_output=True)

    kept = here / "kept"
    assert commit_of(here, kept) == ""
    git("init")
    (here / "game.txt").write_text("1")
    git("add", ".")
    git("commit", "-m", "x")
    clean = commit_of(here, kept)
    assert len(clean) == 12
    kept.mkdir()
    (kept / "a.json").write_text("{}")
    assert commit_of(here, kept) == clean
    (here / "game.txt").write_text("2")
    assert commit_of(here, kept) == clean + "+"


def test_two_playtests_with_one_name_cannot_be_kept(here: Path) -> None:
    twice = [Playtest(Lantern, agents="random"), Playtest(Lantern, agents="random")]
    with pytest.raises(ScheduleError, match="Two playtests"):
        schedule(twice, history="kept")
    assert not (here / ".playtester").exists()


@pytest.mark.parametrize(
    "gates",
    [{"play": 2}, {"plays": 0}, {"wins": 2}, {"without": ["krash"]}, {"at_least": {"clarity": "high"}}],
)
def test_wrong_gates_are_an_error_before_anything_is_played(here: Path, gates: dict) -> None:
    with pytest.raises(GatesError):
        schedule([Playtest(Lantern, agents="random", gates=gates)])


def test_gates_of_a_playtest_are_added_to_those_of_the_plan(here: Path) -> None:
    (here / "plan.toml").write_text(PLAN)
    ((one,), words) = read_plan(here / "plan.toml")
    assert read_gates(one.gates).at_most == {"confusion": 0.4, "longest_quiet": 90}
    assert words["history"] == "kept"
    (here / "plan.toml").write_text(PLAN.replace("plays = 2", "plays = 'two'"))
    with pytest.raises(ScheduleError, match="number 1: gates: `plays`"):
        read_plan(here / "plan.toml")


def test_a_broken_file_is_named(here: Path) -> None:
    _kept(here, 1)
    (here / "kept" / "cave" / "run-1.json").write_text("{")
    with pytest.raises(PlaytesterError, match=r"run-1\.json cannot be read"):
        _missing()
