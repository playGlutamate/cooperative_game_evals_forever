"""The command line itself, without a game."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from playtester import cli, plugins
from playtester.errors import PlaytesterError

REPO = Path(__file__).parents[2]
HEAVY = ("PIL", "mcp", "claude_agent_sdk", "playwright", "asyncio")


@pytest.fixture
def broken(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(args: object) -> int:
        raise PlaytesterError("the moon is gone", "wait for the night")

    module = plugins.load(cli.COMMANDS, "report")
    monkeypatch.setattr(
        module, "add_command", lambda commands: commands.add_parser("report").set_defaults(run=fail)
    )


def test_an_error_says_what_to_do_without_a_traceback(broken: None, capsys: pytest.CaptureFixture) -> None:
    assert cli.run(["report"]) == 2
    assert capsys.readouterr().err == "playtester: the moon is gone\n  fix: wait for the night\n"


def test_the_traceback_is_there_when_asked_for(broken: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLAYTESTER_DEBUG", "1")
    with pytest.raises(PlaytesterError):
        cli.run(["report"])


def test_a_misspelt_command_names_the_real_ones(capsys: pytest.CaptureFixture) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.run(["docter"])
    assert stop.value.code == 2
    assert "doctor" in capsys.readouterr().err


def test_the_list_of_commands_loads_nothing_heavy() -> None:
    code = (
        "import sys; from playtester import cli; cli.run([]);"
        f"print([name for name in {HEAVY} if name in sys.modules], file=sys.stderr)"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, check=True)
    assert done.stderr.strip() == "[]"


@pytest.mark.skipif(sys.platform == "win32", reason="a pipe that closes early is another error there")
def test_a_reader_that_stops_early_is_no_error() -> None:
    command = f'"{sys.executable}" -m playtester | true; echo "${{PIPESTATUS[0]}}"'
    done = subprocess.run(["bash", "-c", command], cwd=REPO, capture_output=True, text=True)
    assert (done.stdout.strip(), done.stderr) == ("0", "")


def test_old_consoles_get_a_mark_and_not_a_crash(tmp_path: Path) -> None:
    folder = tmp_path / "月の庭"
    folder.mkdir()
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONPATH": str(REPO)}
    command = [sys.executable, "-m", "playtester", "init", "--screen", "http://localhost:1", str(folder)]
    done = subprocess.run(command, cwd=tmp_path, env=env, capture_output=True, stdin=subprocess.DEVNULL)
    assert done.returncode == 1
    assert b"Traceback" not in done.stderr
