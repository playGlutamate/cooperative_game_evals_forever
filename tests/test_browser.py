"""The games that run in a browser tab alone. Python stands in for Pyodide: it runs the very same pack."""

import dataclasses
import json
import re
import subprocess
import sys
import zipfile

import pytest

from core import browser
from core.browser import GAMES, BrowserGame
from core.errors import UsageError
from core.tasks import REPO

NO_PYTHON = dict.fromkeys(browser.COUNTED, b"")
PLAY = """
import json, sys
sys.path.insert(0, ".")
from start_game import answer
for method, path, body in json.load(sys.stdin):
    status, kind, content = answer(method, path, body)
    print(json.dumps([status, kind, content.decode()]))
"""
MOVES = {
    "carrot_count_sheep_level_1": ("/api/step", {"name": "right"}),
    "hush": ("/api/step", {"name": "ping"}),
    "neapholm": ("/api/order", {"name": "sleep"}),
    "perihelion": ("/api/step", {"name": "launch", "args": {"angle": 0, "power": 50}}),
    "wickerwood": ("/api/pick", {"number": 1}),
    "deeproot": ("/api/step", {"name": "wait"}),
}
# What needs more files than the first move.
MORE = {"deeproot": [("/api/new", {"together": True}), ("/api/step", {"name": "wait"})]}


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """Everything but Pyodide, which would need a network."""
    folder = tmp_path_factory.mktemp("site")
    with pytest.MonkeyPatch.context() as changes:
        python = dict.fromkeys(browser.RUNTIME, b"python")
        python["pyodide-lock.json"] = b'{"info": {"python": "3.14.2"}}'
        changes.setattr(browser, "_pyodide", lambda: python)
        changes.setattr(browser, "BUILT", ())
        return folder, browser.write(folder)


@pytest.mark.parametrize("arrives", [None, b"something else"])
def test_a_failed_download_leaves_nothing_behind(tmp_path, monkeypatch, arrives):
    file = tmp_path / "pyodide.tgz"
    if arrives:
        file.write_bytes(arrives)
    monkeypatch.setattr(browser, "PYODIDE", file.as_uri())
    with pytest.raises(UsageError, match="--no-games"):
        browser.write(tmp_path / "site")
    assert not (tmp_path / "site").exists()


@pytest.mark.parametrize("game", GAMES, ids=lambda game: game.name)
def test_a_page_invites_to_a_place_that_exists(site, game: BrowserGame):
    page = (site[0] / game.name / "index.html").read_text("utf-8")
    assert f'href="{browser.REPOSITORY}/blob/main/{game.add}">{game.invitation}</a>' in page
    file, _, place = game.add.partition("#")
    headings = re.findall(r"^#+ (.+)$", (REPO / file).read_text("utf-8"), re.MULTILINE)
    assert not place or place in {re.sub(r"[^\w -]", "", h).lower().replace(" ", "-") for h in headings}


def test_a_page_with_a_strict_policy_may_load_our_scripts(site):
    page = (site[0] / "deeproot" / "game.html").read_text("utf-8")
    assert "script-src 'self' 'unsafe-inline'; worker-src 'self'" in page and "connect-src 'self'" in page


def test_a_pack_holds_only_what_the_game_reads(site):
    with zipfile.ZipFile(site[0] / "carrot_count_sheep_level_1" / "game.zip") as pack:
        names = pack.namelist()
    assert any(name.endswith("replay.json") for name in names)
    assert not [name for name in names if "transcript" in name or "/tests/" in name]


def test_a_stray_file_or_a_link_is_never_packed(tmp_path, monkeypatch):
    home = tmp_path / "playtest_environments" / "so" / "someone" / "a_game"
    (home / "environment").mkdir(parents=True)
    monkeypatch.setattr(browser, "REPO", tmp_path)
    monkeypatch.setattr(browser, "PAGE", tmp_path / "core" / "site_page")
    monkeypatch.setattr(browser, "ENVIRONMENTS", tmp_path / "playtest_environments")
    game = BrowserGame("a_game", "a_game.server", "Server", ())
    with pytest.raises(UsageError, match="clone"):
        browser._files(game)
    git = ["git", "-C", str(tmp_path)]
    (home / "environment" / "game.py").write_text("known", encoding="utf-8")
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    (home / "environment" / "my_notes.txt").write_text("private", encoding="utf-8")
    assert [file.name for file in browser._files(game)] == ["game.py"]
    try:
        (home / "environment" / "link.json").symlink_to(tmp_path / "elsewhere.json")
    except OSError:
        pytest.skip("this system makes no links")
    subprocess.run([*git, "add", "."], check=True)
    with pytest.raises(UsageError, match=r"link\.json"):
        browser._files(game)


@pytest.mark.skipif(sys.platform == "win32", reason="the script needs a Unix shell")
def test_a_built_game_gets_the_same_bar(tmp_path, monkeypatch):
    game = browser.BUILT[0]
    script = tmp_path / "build.sh"
    script.write_text('mkdir "$1" && echo "the game" >"$1/index.html"', encoding="utf-8")
    browser._build(dataclasses.replace(game, script=str(script)), tmp_path / "page")
    assert (tmp_path / "page" / "game.html").read_text("utf-8") == "the game\n"
    assert "All games" in (tmp_path / "page" / "index.html").read_text("utf-8")
    script.write_text("echo no compiler here >&2; exit 3", encoding="utf-8")
    with pytest.raises(UsageError, match="no compiler here"):
        browser._build(dataclasses.replace(game, script=str(script)), tmp_path / "other")
    monkeypatch.setattr(
        browser, "_pyodide", lambda: {"pyodide-lock.json": b'{"info": {"python": "3"}}'} | NO_PYTHON
    )
    monkeypatch.setattr(browser, "GAMES", ())
    monkeypatch.setattr(browser, "BUILT", (dataclasses.replace(game, script=str(script), tool="sh"),))
    with pytest.raises(UsageError, match="no compiler here"):
        browser.write(tmp_path / "site")
    assert not (tmp_path / "site").exists()
    monkeypatch.setattr(browser, "BUILT", (game,))
    monkeypatch.setattr(browser.shutil, "which", lambda tool: None)
    assert browser.missing() == {game.name: game.install}


def test_the_licenses_are_told(site):
    text = (site[0] / "LICENSES.txt").read_text(encoding="utf-8")
    assert f"Pyodide {browser.VERSION}" in text and "Mozilla Public License 2.0" in text
    assert "CPython 3.14.2" in text and "Python Software Foundation License" in text


def test_every_game_gets_a_page(site):
    folder, written = site
    assert written == {game.name: f"{game.name}/index.html" for game in GAMES}
    for page in written.values():
        assert (folder / page).is_file()


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such rights")
def test_a_web_server_may_read_everything(site):
    for path in (site[0], *site[0].rglob("*")):
        wanted = 0o055 if path.is_dir() else 0o044
        assert path.stat().st_mode & wanted == wanted, path


@pytest.mark.parametrize("game", GAMES, ids=lambda game: game.name)
def test_a_page_asks_nothing_of_another_site(site, game: BrowserGame):
    folder = site[0] / game.name
    page = (folder / "index.html").read_text("utf-8") + (folder / "game.html").read_text("utf-8")
    for script, link in re.findall(r'<(\w+)[^>]* (?:src|href)="([^"]+)"', page):
        if script in ("script", "link", "img", "iframe") and not link.startswith("data:"):
            assert not re.match(r"/|\w+:", link), link
            assert (folder / link).is_file(), link


@pytest.mark.parametrize("game", GAMES, ids=lambda game: game.name)
def test_the_pack_plays_without_the_repository_or_pillow(site, tmp_path, game: BrowserGame):
    with zipfile.ZipFile(site[0] / game.name / "game.zip") as pack:
        pack.extractall(tmp_path)
    start = tmp_path / "start_game.py"
    start.write_text(start.read_text("utf-8").replace("/repository/", f"{tmp_path.as_posix()}/"), "utf-8")
    path, body = MOVES[game.name]
    asked = [("GET", f"/{ask}", "") for ask in game.asks]
    asked += [("POST", path, json.dumps(body)), *asked]
    asked += [("POST", path, json.dumps(body)) for path, body in MORE.get(game.name, ())]
    done = subprocess.run(
        [sys.executable, "-I", "-c", PLAY.replace('"."', repr(str(tmp_path)))],
        input=json.dumps(asked), capture_output=True, text=True, timeout=60, cwd=tmp_path,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    answers = [json.loads(line) for line in done.stdout.splitlines()]
    assert [(status, kind) for status, kind, _ in answers] == [(200, "application/json")] * len(asked), (
        answers
    )
    before, after = answers[0][2], answers[len(game.asks) + 1][2]
    assert before != after, "the move changed nothing"
    page = (site[0] / game.name / "game.html").read_text("utf-8")
    found = re.search(r"window.browserGame = (.*);</script>", page)
    first = json.loads(found[1])["first"]
    for ask, (_, _, shown) in zip(game.asks, answers, strict=False):
        assert first[ask] == shown, f"{ask}: the page shows something else at first"
