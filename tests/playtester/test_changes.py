"""Only what changed is played again. No model is asked."""

import json
import subprocess
from pathlib import Path

import pytest

from playtester import Playtest, cli, ready, schedule
from playtester.changes import Versions
from playtester.errors import PlaytesterError
from playtester.examples.lantern import Lantern
from playtester.history import read
from playtester.scheduler import ScheduleError

GAME = """\
class Moon:
    actions = [{"name": "wait"}]
    def reset(self): pass
    def act(self, name, arguments): pass
    def observe(self): return "a quiet moon"
"""
PLAN = """\
history = "kept"
[[playtest]]
game = "moon"
agents = ["random"]
runs = 2
max_actions = 2
"""


@pytest.fixture(autouse=True)
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "moon").mkdir()
    (tmp_path / "moon" / "playtester_game.py").write_text(GAME)
    (tmp_path / "moon" / "playtester.toml").write_text('[game]\npython = "playtester_game:Moon"\n')
    (tmp_path / "plan.toml").write_text(PLAN)
    return tmp_path


def _schedule(capsys: pytest.CaptureFixture[str], *more: str) -> list[str]:
    capsys.readouterr()
    assert cli.run(["schedule", "plan.toml", "--changed", "--json", *more]) == 0
    return [one["status"] for one in json.loads(capsys.readouterr().out)]


def test_a_run_is_played_once_for_each_version(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _schedule(capsys) == ["playing", "playing"]
    assert _schedule(capsys) == ["unchanged", "unchanged"]
    # The plan's own words for people change nothing for a player.
    (here / "plan.toml").write_text(PLAN + 'labels = { level = "1" }\ngates = { plays = 2 }\n')
    assert _schedule(capsys) == ["unchanged", "unchanged"]
    (here / "plan.toml").write_text(PLAN.replace("max_actions = 2", "max_actions = 3"))
    assert _schedule(capsys) == ["playing", "playing"]
    (here / "moon" / "playtester_game.py").write_text(GAME.replace("quiet", "loud"))
    assert _schedule(capsys) == ["playing", "playing"]
    assert len({one.version for one in read(here / "kept", "moon")}) == 3


def test_a_gate_can_ask_for_plays_of_this_version(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (here / "plan.toml").write_text(PLAN + "gates = { plays = 2, current = true }\n")
    _schedule(capsys)
    assert cli.run(["ready", "plan.toml"]) == 0
    (here / "moon" / "playtester_game.py").write_text(GAME.replace("quiet", "loud"))
    assert cli.run(["ready", "plan.toml"]) == 1
    assert "0 of 2 plays of this version" in capsys.readouterr().out


def test_it_goes_on_after_a_stop(here: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _schedule(capsys)
    broken, whole = sorted((here / "kept" / "moon").glob("*.json"))
    broken.write_text(broken.read_text().replace('"whole": true', '"whole": false'))
    assert sorted(_schedule(capsys)) == ["playing", "unchanged"]
    whole.unlink()
    assert sorted(_schedule(capsys)) == ["playing", "unchanged"]


def test_seeds_and_players_must_be_the_same(here: Path) -> None:
    def play(**more: object) -> list[str]:
        one = Playtest("moon", max_actions=2, **more)
        return [r.status for r in schedule([one], history="kept", only_changed=True)]

    assert play(agents="random", seed=7) == ["playing"]
    assert play(agents="random", seed=6, runs=2) == ["playing", "unchanged"]
    (here / "moon" / "moves.txt").write_text("wait\n")
    assert play(agents="script:moves.txt", seed=7) == ["playing"]


def test_a_named_goal_that_changes_is_played_again(here: Path) -> None:
    settings = here / "moon" / "playtester.toml"
    before = settings.read_text()

    def play(text: str) -> str:
        settings.write_text(f'{before}[goals.night]\ntext = "{text}"\n')
        one = Playtest("moon", agents="random", max_actions=2, goal="night", watch="moon/*.py")
        return schedule([one], history="kept", only_changed=True)[0].status

    assert [play("Wait."), play("Wait."), play("Wait long.")] == ["playing", "unchanged", "playing"]


def test_each_part_of_a_game_is_kept_and_judged_by_itself(here: Path) -> None:
    settings = here / "moon" / "playtester.toml"
    parts = settings.read_text() + '[goals.day]\ntext = "Wait."\n[goals.night]\ntext = "{}"\n'
    settings.write_text(parts.format("Sleep."))
    whole = Playtest("moon", agents="random", max_actions=2, goal="all", watch="moon/*.py",
                     gates={"current": True})  # fmt: skip

    def play() -> list[str]:
        return [one.status for one in schedule([whole], history="kept", only_changed=True)]

    assert [one.ready for one in ready([whole], "kept")] == [False, False]
    assert play() == ["playing", "playing"]
    assert play() == ["unchanged", "unchanged"]
    settings.write_text(parts.format("Dream."))
    assert [(one.name, one.ready) for one in ready([whole], "kept")] == [
        ("moon, day", True), ("moon, night", False),
    ]  # fmt: skip
    assert play() == ["unchanged", "playing"]


def test_an_earlier_result_never_looks_like_a_new_one(here: Path) -> None:
    one = Playtest("moon", agents="random", max_actions=2)
    schedule([one], history="kept")
    (old,) = schedule([one], history="kept", only_changed=True)
    assert old.ok and old.report is None and old.path is None and old.enjoyment is None and old.cost == 0
    assert f"unchanged since {old.kept.began[:10]}, not played again" in str(old)


def test_what_nobody_can_compare_is_always_played() -> None:
    one = Playtest(Lantern, agents="random", max_actions=2)
    for _ in range(2):
        assert schedule([one], history="kept", only_changed=True)[0].report is not None
    with pytest.raises(ScheduleError, match="history"):
        schedule([one], only_changed=True)


def _version(folder: Path, *watch: str) -> str:
    return Versions(folder).of(watch, folder / "moon", [folder / "kept"], {})


@pytest.mark.parametrize("git", [False, True])
def test_the_files_that_count(here: Path, git: bool) -> None:
    if git:
        subprocess.run(["git", "init"], check=True, capture_output=True)
    (here / ".gitignore").write_text("*.log\nbuild\n")
    (here / "build").mkdir()
    (here / "build" / "game.bin").write_text("1")
    everything, one_file = _version(here), _version(here, "moon/playtester_game.py")
    no_notes, built = _version(here, "moon", "!*.md"), _version(here, "build")
    (here / "moon" / "NOTES.md").write_text("new")
    assert _version(here) != everything
    assert _version(here, "moon", "!*.md") == no_notes
    assert _version(here, "moon/playtester_*.py") == one_file
    if git:
        before = _version(here)
        (here / "moon" / "a.log").write_text("noise")
        assert _version(here) == before
    (here / "build" / "game.bin").write_text("2")
    assert _version(here, "build") != built  # Ignored as a whole, and asked for by name.
    with pytest.raises(PlaytesterError, match="no file 'mon'"):
        _version(here, "mon")
