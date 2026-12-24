"""`playtester doctor` on small games in Python."""

import sys
import textwrap
from pathlib import Path

import pytest

from playtester import checks, cli, engines
from playtester.checks import Need, Place

GOOD = """\
class Moon:
    actions = [{"name": "wait", "description": "Let time pass"}]
    def act(self, name, arguments): pass
    def observe(self): return "The moon shines."
"""


@pytest.fixture
def game(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> Path:
    """Each has a module name of its own, because Python remembers a module that it has loaded."""
    name = f"moon_{abs(hash(request.node.name))}"
    (tmp_path / f"{name}.py").write_text(GOOD)
    (tmp_path / "playtester.toml").write_text(f'[game]\npython = "{name}:Moon"\n')
    monkeypatch.chdir(tmp_path)
    return tmp_path / f"{name}.py"


def test_a_good_game_is_ready(game: Path, capsys: pytest.CaptureFixture) -> None:
    assert cli.run(["doctor"]) == 0
    said = capsys.readouterr().out
    assert said.startswith("ready\n")
    assert "Moon starts, and answers to `wait`" in said


def test_it_works_from_a_folder_below(
    game: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    below = game.parent / "art"
    below.mkdir()
    monkeypatch.chdir(below)
    assert cli.run(["doctor"]) == 0


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('return "The moon shines."', 'raise RuntimeError("no moon")', "no moon"),
        ('return "The moon shines."', 'return ""', "shows a player nothing"),
        ('[{"name": "wait", "description": "Let time pass"}]', "[]", "at least one action"),
        ("class Moon", "class Sun", "has no `Moon`"),
        ("    def act", "    def __init__(self): self.no_such_thing\n    def act", "no_such_thing"),
        ("class Moon", "import not_there\nclass Moon", "not_there"),
        ("class Moon", "class Moon Moon", "SyntaxError"),
    ],
)
def test_a_broken_game_says_what_is_wrong(
    game: Path, capsys: pytest.CaptureFixture, old: str, new: str, expected: str
) -> None:
    game.write_text(GOOD.replace(old, new))
    assert cli.run(["doctor"]) == 1
    said = capsys.readouterr().out
    assert said.startswith("not ready")
    assert expected in said
    assert "MISSING" in said


def test_without_settings_it_names_init(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.chdir(tmp_path)
    assert cli.run(["doctor"]) == 1
    said = capsys.readouterr().out
    assert said.startswith("not ready: playtester.toml\n")
    assert "playtester init" in said


def test_a_wrong_setting_is_shown_with_its_line(game: Path, capsys: pytest.CaptureFixture) -> None:
    (game.parent / "playtester.toml").write_text('[game]\npyton = "a:b"\n')
    assert cli.run(["doctor"]) == 1
    said = capsys.readouterr().out
    assert "line 2" in said and "`python`" in said


def test_a_check_that_fails_hides_nothing(
    game: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    from playtester.checks import installed

    def broken(place: Place) -> list[Need]:
        raise ZeroDivisionError("oh")

    monkeypatch.setattr(installed, "needs", broken)
    assert cli.run(["doctor", "--no-start"]) == 0
    said = capsys.readouterr().out
    assert said.startswith("ready, but the game was not started\n")
    assert "ZeroDivisionError: oh" in said


def test_a_plain_python_game_from_init_to_ready(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "main.py").touch()
    assert cli.run(["init", "--yes"]) == 0
    assert "TODO" in capsys.readouterr().out
    assert cli.run(["doctor"]) == 1
    assert "what a player sees" in capsys.readouterr().out
    file = tmp_path / "playtester_game.py"
    file.write_text(file.read_text().replace("raise NotImplementedError(", "return str("))
    assert cli.run(["init", "--yes"]) == 0
    assert "Nothing was changed" in capsys.readouterr().out


def test_the_checks_have_what_doctor_needs() -> None:
    from playtester import plugins

    for check in plugins.load_all(checks.__name__):
        assert check.TITLE and callable(check.needs)
    assert engines.engines()


def test_a_game_for_several_players(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code = "class Duel:\n    players, turn = (1, 2), 2\n    def hit(self, player): self.turn = 1\n"
    (tmp_path / "duel_for_doctor.py").write_text(code + "    def __str__(self): return str(self.turn)\n")
    (tmp_path / "playtester.toml").write_text('[game]\npython = "duel_for_doctor:Duel"\n')
    monkeypatch.chdir(tmp_path)
    assert cli.run(["doctor"]) == 0
    assert "answers to `hit`" in capsys.readouterr().out


def test_a_game_with_a_server_is_tried_with_its_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    program = """\
        import os, socket, sys
        if sys.argv[1:] == ["server"]:
            listener = socket.create_server(("127.0.0.1", 0))
            open("port", "w").write(str(listener.getsockname()[1]))
            print("open", flush=True)
            while True:
                listener.accept()
        from playtester.adapters.python.playtester_adapter import serve
        socket.create_connection(("127.0.0.1", int(open("port").read())), timeout=5)
        class Moon:
            actions = [{"name": "wait"}]
            def act(self, name, arguments): pass
            def observe(self): return "I am " + os.environ["PLAYTESTER_PLAYER"]
        serve(Moon())
        """
    (tmp_path / "moon.py").write_text(textwrap.dedent(program))
    package = Path(checks.__file__).parents[2].as_posix()
    (tmp_path / "playtester.toml").write_text(
        f"[game]\nserver = ['{sys.executable}', 'moon.py', 'server']\n"
        f"command = ['{sys.executable}', 'moon.py']\n"
        f"players = ['ann', 'bob']\nenv = {{ PYTHONPATH = '{package}' }}\n"
    )
    monkeypatch.chdir(tmp_path)
    assert cli.run(["doctor"]) == 0
    assert "--mode co-op" in capsys.readouterr().out
    assert cli.run(["run", "--agent", "random"]) == 2
    said = capsys.readouterr().err
    assert "ann, bob" in said and "--mode co-op" in said
