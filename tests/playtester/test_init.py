"""`playtester init` on made-up engines and games."""

import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from playtester import adapters, cli, engines, initialise
from playtester.install import NAME
from playtester.settings import read_settings

ADAPTER = """\
title = "Moonlight 3"
next = ["Open {name} and press the moon"]
[[detect]]
file = "game.moon"
[[detect]]
file = "Settings/*.lune"
contains = "Moonlight"
root = ".."
[[copy]]
from = "addon"
to = "addons/playtester"
"""
CODE = """\
from pathlib import Path
from playtester.engines import Change

def changes(root: Path) -> list[Change]:
    file = root / "game.moon"
    text = file.read_text(encoding="utf-8-sig")
    if "playtester" in text:
        return []
    return [Change(Path("game.moon"), text + "use playtester\\n", "switches it on")]
"""


@pytest.fixture
def moonlight(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An engine called moonlight, instead of the real ones."""
    folder = tmp_path / "adapters" / "moonlight"
    (folder / "addon/deep").mkdir(parents=True)
    (folder / "adapter.toml").write_text(ADAPTER)
    (folder / "playtester.toml").write_text('[game]\nname = "{name}"\nengine = "moonlight"\n')
    (folder / "__init__.py").write_text(CODE)
    (folder / "addon/client.moon").write_bytes(b"hello\nworld\n")
    (folder / "addon/deep/picture.png").write_bytes(b"\x89PNG\r\n\x00")
    monkeypatch.setattr(engines, "ADAPTERS", folder.parent)
    monkeypatch.setattr(adapters, "__path__", [str(folder.parent)])
    monkeypatch.delitem(sys.modules, "playtester.adapters.moonlight", raising=False)
    yield folder
    sys.modules.pop("playtester.adapters.moonlight", None)


@pytest.fixture
def game(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Windows allows no quotes in a name.
    folder = tmp_path / ("My 'Moon' Gärten" if sys.platform == "win32" else 'My "Moon" Gärten')
    folder.mkdir()
    (folder / ".git").mkdir()
    (folder / "game.moon").write_bytes(b"start\r\n")
    monkeypatch.chdir(folder)
    return folder


def _files(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_it_writes_everything_once(moonlight: Path, game: Path, capsys: pytest.CaptureFixture) -> None:
    assert cli.run(["init", "--yes"]) == 0
    files = _files(game)
    assert set(files) == {
        ".agents/skills/is-it-fun/SKILL.md", ".claude/skills/is-it-fun/SKILL.md", ".gitignore", "AGENTS.md",
        "addons/playtester/client.moon", "addons/playtester/deep/picture.png",
        "game.moon", "playtester.toml",
    }  # fmt: skip
    assert files["game.moon"] == b"start\r\nuse playtester\r\n"
    assert engines.tomllib.loads(files["playtester.toml"].decode())["game"]["name"] == game.name
    said = capsys.readouterr().out
    assert "+use playtester" in said
    assert f"1. Open {game.name} and press the moon" in said
    assert "3. playtester doctor" in said

    assert cli.run(["init", "--yes"]) == 0
    assert _files(game) == files
    assert "Nothing was changed" in capsys.readouterr().out


@pytest.mark.parametrize("flags", [[], ["--dry-run"], ["--dry-run", "--yes"]])
def test_without_a_yes_it_changes_nothing(
    moonlight: Path, game: Path, monkeypatch: pytest.MonkeyPatch, flags: list[str]
) -> None:
    before = _files(game)
    monkeypatch.setattr(sys, "stdin", open(__file__))  # not a terminal
    assert cli.run(["init", *flags]) == (0 if flags else 1)
    assert _files(game) == before


def test_your_own_changes_stay(moonlight: Path, game: Path, capsys: pytest.CaptureFixture) -> None:
    (game / "AGENTS.md").write_text("# Mine\n")
    (game / ".gitignore").write_text("*.o")
    cli.run(["init", "--yes"])
    client, settings = game / "addons/playtester/client.moon", game / "playtester.toml"
    client.write_text("mine")
    settings.write_text("# mine\n")
    (game / "AGENTS.md").write_text(
        (game / "AGENTS.md").read_text().replace("## Playtest", "## Old") + "End\n"
    )
    assert cli.run(["init", "--yes"]) == 0
    assert "keep   addons/playtester/client.moon" in capsys.readouterr().out
    assert (client.read_text(), settings.read_text()) == ("mine", "# mine\n")
    assert (game / ".gitignore").read_text() == "*.o\n.playtester/\n"
    text = (game / "AGENTS.md").read_text()
    assert text.startswith("# Mine\n\n<!-- playtester: start")
    assert text.endswith("<!-- playtester: end -->\nEnd\n")
    assert "## Playtest" in text and "## Old" not in text
    cli.run(["init", "--yes", "--replace"])
    assert client.read_text() == "hello\nworld\n"
    assert settings.read_text() == "# mine\n"


def test_line_ends_from_git_on_windows_are_no_change(moonlight: Path, game: Path) -> None:
    cli.run(["init", "--yes"])
    for file in ("addons/playtester/client.moon", "AGENTS.md", ".gitignore"):
        path = game / file
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    before = _files(game)
    cli.run(["init", "--yes"])
    assert _files(game) == before


def test_the_skill_is_one_that_both_agents_load(moonlight: Path, game: Path) -> None:
    """Codex refuses a name of over 64 letters and a description of over 1024."""
    cli.run(["init", "--yes"])
    codex, claude = ((game / one).read_text(encoding="utf-8") for one in initialise.SKILLS)
    assert codex == claude
    _, front, _ = codex.split("---\n", 2)
    fields = dict(line.split(": ", 1) for line in front.splitlines())
    assert set(fields) == {"name", "description"}
    assert fields["name"] == initialise.SKILLS[0].parent.name
    assert len(fields["description"]) <= 1024


def test_a_repository_with_only_claude_md_gets_no_second_file(moonlight: Path, game: Path) -> None:
    (game / "CLAUDE.md").write_text("Be kind.\n")
    cli.run(["init", "--yes"])
    assert not (game / "AGENTS.md").exists()
    assert (game / "CLAUDE.md").read_text().startswith("Be kind.\n\n<!-- playtester: start")


def test_it_finds_a_game_below_and_above(
    moonlight: Path, game: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    known = engines.engines()
    (game / "src/deep").mkdir(parents=True)
    assert engines.find_games(game / "src/deep", known)[0].root == game
    nested = game / "src/other/Settings"
    nested.mkdir(parents=True)
    (nested / "version.lune").write_text("Made with Moonlight")
    assert [found.root for found in engines.find_games(game / "src", known)] == [nested.parent]
    (nested / "version.lune").write_text("Made with something else")
    assert engines.find_games(game / "src", known)[0].root == game


def test_it_never_looks_above_the_repository(moonlight: Path, game: Path) -> None:
    inner = game / "vendor"
    (inner / ".git").mkdir(parents=True)
    assert engines.find_games(inner, engines.engines()) == []


def test_a_fallback_never_wins_over_an_engine(moonlight: Path, game: Path) -> None:
    other = moonlight.parent / "plain"
    other.mkdir()
    (other / "adapter.toml").write_text('title = "Plain"\nfallback = true\n[[detect]]\nfile = "*.py"\n')
    (game / "tool.py").touch()
    (game / "sub").mkdir()
    (game / "game.moon").rename(game / "sub/game.moon")
    assert [f.engine.name for f in engines.find_games(game, engines.engines())] == ["moonlight"]
    (game / "sub/game.moon").unlink()
    assert [f.engine.name for f in engines.find_games(game, engines.engines())] == ["plain"]


def test_two_games_or_none_are_explained(moonlight: Path, game: Path, capsys: pytest.CaptureFixture) -> None:
    (game / "game.moon").unlink()
    assert cli.run(["init", "--yes"]) == 2
    assert "Looked for: Moonlight 3" in capsys.readouterr().err
    for name in ("one", "two"):
        (game / name).mkdir()
        (game / name / "game.moon").touch()
    assert cli.run(["init", "--yes"]) == 2
    assert "more than one game" in capsys.readouterr().err
    assert cli.run(["init", "--yes", "one"]) == 0
    assert (game / "one/playtester.toml").exists()


def test_an_adapter_cannot_write_outside_the_game(moonlight: Path, game: Path) -> None:
    code = (moonlight / "__init__.py").read_text().replace('Path("game.moon")', 'Path("../game.moon")')
    (moonlight / "__init__.py").write_text(code)
    assert cli.run(["init", "--yes"]) == 2
    assert not (game / "playtester.toml").exists()


def test_the_workflow_goes_to_the_top_of_the_repository(moonlight: Path, game: Path) -> None:
    (game / "one").mkdir()
    (game / "game.moon").rename(game / "one/game.moon")
    assert cli.run(["init", "--yes", "--github"]) == 0
    text = (game / ".github/workflows/playtest.yml").read_text()
    assert f'uv tool install "{NAME}' in text


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("http://localhost:8000", {"url": "http://localhost:8000"}),
        ("web/index.html", {"url": "web/index.html"}),
        ("./my game", {"command": ["./my game"]}),
        (
            f"{Path(sys.executable).as_posix()} -m http.server",
            {"command": [sys.executable, "-m", "http.server"]},
        ),
    ],
)
def test_the_screen_way_needs_no_engine(game: Path, target: str, expected: dict) -> None:
    (game / "web").mkdir()
    (game / "web/index.html").touch()
    (game / "my game").touch()
    assert cli.run(["init", "--yes", "--screen", target]) == 0
    written = engines.tomllib.loads((game / "playtester.toml").read_text(encoding="utf-8"))["game"]
    settings = read_settings((game / "playtester.toml").read_text(encoding="utf-8"), game / "playtester.toml")
    assert settings.game.how == "screen"
    # an address says it all; a command could also be a game with an adapter in it
    way = {"way": "screen"} if "command" in expected else {}
    assert written == {"name": game.name, **way, **expected}


def test_the_screen_way_can_be_set_up_again_with_goals_filled_in(game: Path) -> None:
    (game / "index.html").write_text("<title>Moon</title>", encoding="utf-8")
    words = ["init", "--yes", "--screen", "index.html"]
    assert cli.run(words) == 0
    assert cli.run(words) == 0
    file = game / "playtester.toml"
    filled = file.read_text(encoding="utf-8").replace('short = ""', 'short = "Land on the moon."')
    file.write_text(filled, encoding="utf-8")
    assert cli.run(words) == 0
    assert file.read_text(encoding="utf-8") == filled
    file.write_text(filled.replace("index.html", "other.html"), encoding="utf-8")
    assert cli.run(words) == 2


def test_a_screen_program_must_exist(game: Path, capsys: pytest.CaptureFixture) -> None:
    assert cli.run(["init", "--yes", "--screen", "./nothing"]) == 2
    assert "no program" in capsys.readouterr().err


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such terminals")
@pytest.mark.parametrize(("answer", "written"), [("y", True), ("", True), ("n", False)])
def test_it_asks_at_a_terminal(game: Path, answer: str, written: bool) -> None:
    import pty

    ours, theirs = pty.openpty()
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).parents[2])}
    command = [sys.executable, "-m", "playtester", "init", "--screen", "http://localhost:1"]
    with subprocess.Popen(command, stdin=theirs, stdout=subprocess.PIPE, env=env) as running:
        os.write(ours, (answer + "\n").encode())
        said, _ = running.communicate(timeout=30)
    os.close(ours)
    os.close(theirs)
    assert b"Write this?" in said
    assert (game / "playtester.toml").exists() is written


REAL = [engine.name for engine in engines.engines()]


@pytest.mark.parametrize("name", REAL)
def test_every_real_adapter_is_complete(name: str, tmp_path: Path) -> None:
    engine = engines.engine(name)
    if name == "godot":  # Its settings depend on what the project says.
        (tmp_path / "project.godot").write_text('config_version=5\n[application]\nconfig/name="Moon"\n')
    text = engine.settings(tmp_path)
    values = engines.tomllib.loads(text)
    assert values["game"].get("engine", name) == name
    assert (engine.folder / "README.md").is_file()
    assert len(list(engine.copies(tmp_path))) >= len(engine.copy)
    read_settings(text, tmp_path / "playtester.toml")
    assert engine.detect or engine.function("find")


def test_a_file_of_an_adapter_is_never_taken_for_what_the_adapter_says(monkeypatch) -> None:
    """Importing `adapters/python/environment.py` once made every second start of a game fail."""
    python = next(engine for engine in engines.engines() if engine.name == "python")
    package = importlib.import_module("playtester.adapters.python")
    monkeypatch.setattr(package, "environment", os, raising=False)
    assert python.function("environment") is None
