"""What `init` finds out about a web game."""

import json
import tomllib
from pathlib import Path

import pytest

from playtester import engines


def _settings(root: Path) -> dict:
    (found,) = engines.find_games(root, engines.engines())
    assert (found.engine.name, found.root) == ("web", root)
    return tomllib.loads(found.engine.settings(root))["game"]


def test_a_plain_page_is_opened_as_a_file(tmp_path: Path) -> None:
    (tmp_path / "index.html").touch()
    assert _settings(tmp_path) == {"name": tmp_path.name, "url": "index.html"}


@pytest.mark.parametrize(
    ("page", "package", "expected"),
    [
        ("<TITLE>\n Moon &amp; Sun </TITLE>", '{"name": "moon"}', "Moon & Sun"),
        ("<title>Vite App</title>", '{"name": "moon"}', "moon"),
        ("", "not json", None),
    ],
)
def test_the_name_is_what_the_project_calls_itself(
    tmp_path: Path, page: str, package: str, expected: str | None
) -> None:
    (tmp_path / "index.html").write_text(page)
    (tmp_path / "package.json").write_text(package)
    assert _settings(tmp_path)["name"] == (expected or tmp_path.name)


@pytest.mark.parametrize(
    ("package", "lock", "command", "port"),
    [
        ({"scripts": {"dev": "vite"}, "devDependencies": {"vite": "7"}}, "", "npm run dev", 5173),
        ({"scripts": {"start": "x"}, "devDependencies": None}, "yarn.lock", "yarn run start", 8080),
    ],
)
def test_a_page_with_a_server(tmp_path: Path, package: dict, lock: str, command: str, port: int) -> None:
    package["dependencies"] = {"phaser": "3"}
    (tmp_path / "package.json").write_text(json.dumps(package))
    if lock:
        (tmp_path / lock).touch()
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist/index.html").touch()
    got = _settings(tmp_path)
    assert (got["command"], got["url"]) == (command, f"http://localhost:{port}")


@pytest.mark.parametrize(
    ("code", "port"),
    [
        ("const port = process.env.PORT || 8423;", 8423),
        ("const PORT = Number(process.env.PORT ?? 9000)", 9000),
        ("app.listen(4321, () => {})", 4321),
        ("console.log('hello')", 8080),
    ],
)
def test_the_port_of_a_server_comes_from_its_own_file(tmp_path: Path, code: str, port: int) -> None:
    (tmp_path / "package.json").write_text('{"scripts": {"start": "node server.js"}}')
    (tmp_path / "server.js").write_text(code)
    (tmp_path / "index.html").touch()
    assert _settings(tmp_path)["url"] == f"http://localhost:{port}"
