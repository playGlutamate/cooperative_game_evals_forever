"""The shell scripts of the CI jobs, with stand-ins for what they call."""

import os
import shutil
import subprocess
import sys

import pytest

from core.tasks import REPO

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="these run on GitHub's Ubuntu only")
LINK = "playtest_environments/so/someone/linked"


def git(folder, *words):
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false")
    command = ["git", *identity, "-c", "protocol.file.allow=always", *words]
    subprocess.run(command, cwd=folder, check=True, capture_output=True)


@pytest.fixture
def linked(tmp_path):
    """A repository whose second commit links a game, and that game's own repository."""
    theirs, ours, clone = tmp_path / "theirs", tmp_path / "ours", tmp_path / "clone"
    for folder, file in ((theirs, "rules.py"), (ours, "README.md")):
        folder.mkdir()
        git(folder, "init", "-b", "main")
        (folder / file).write_text("one\n", "utf-8")
        git(folder, "add", ".")
        git(folder, "commit", "-m", "first")
    git(ours, "submodule", "add", theirs.as_uri(), LINK)
    git(ours, "commit", "-m", "link")
    git(tmp_path, "clone", ours.as_uri(), "clone")
    return theirs, clone


def fetch(clone, *since):
    allowed = {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "protocol.file.allow",
        "GIT_CONFIG_VALUE_0": "always",
    }
    script = REPO / ".github" / "fetch_linked_games.sh"
    return subprocess.run(
        ["sh", str(script), *since], cwd=clone, capture_output=True, text=True, env=os.environ | allowed
    )


def test_a_linked_game_is_fetched(linked):
    _, clone = linked
    done = fetch(clone, "HEAD^1")
    assert done.returncode == 0 and "::" not in done.stdout
    assert (clone / LINK / "rules.py").is_file()


def test_a_game_that_is_gone_stops_only_the_change_that_links_it(linked):
    theirs, clone = linked
    theirs.rename(theirs.with_name("gone"))
    done = fetch(clone, "HEAD^1")
    assert done.returncode == 1 and "::error::" in done.stdout and LINK in done.stdout
    assert fetch(clone).returncode == 0  # main
    (clone / "README.md").write_text("two\n", "utf-8")
    git(clone, "commit", "-am", "something else")
    done = fetch(clone, "HEAD^1")
    assert done.returncode == 0 and "::warning::" in done.stdout


def test_a_repository_that_was_only_added_is_no_link(linked):
    """Somebody makes a game with its own .git and runs `git add .`. Git keeps only the name of a commit."""
    _, clone = linked
    stray = clone / "playtest_environments/ma/maker/game"
    stray.mkdir(parents=True)
    git(stray, "init", "-b", "main")
    (stray / "rules.py").write_text("one\n", "utf-8")
    git(stray, "add", ".")
    git(stray, "commit", "-m", "mine")
    git(clone, "add", ".")
    git(clone, "commit", "-m", "my game")
    shutil.rmtree(stray)
    done = fetch(clone, "HEAD^1")
    assert done.returncode == 1 and "is a git repository of its own" in done.stdout


def test_a_link_cannot_say_that_it_is_not_to_be_fetched(linked):
    _, clone = linked
    git(clone, "config", "--file", ".gitmodules", f"submodule.{LINK}.update", "none")
    assert fetch(clone, "HEAD^1").returncode == 0
    assert (clone / LINK / "rules.py").is_file()


def test_a_link_cannot_hide_that_it_moved(linked):
    _, clone = linked
    git(clone, "config", "--file", ".gitmodules", f"submodule.{LINK}.ignore", "all")
    git(clone, "commit", "-am", "ignore")
    git(clone, "update-index", "--cacheinfo", f"160000,{'1' * 40},{LINK}")
    git(clone, "commit", "-m", "move to a commit that nobody has")
    done = fetch(clone, "HEAD^1")
    assert done.returncode == 1 and "::error::" in done.stdout


def test_a_name_with_an_accent_is_a_name(linked):
    theirs, clone = linked
    name = "playtest_environments/so/someone/jeu_\u00e9"
    git(clone, "submodule", "add", theirs.as_uri(), name)
    git(clone, "commit", "-m", "link")
    shutil.rmtree(clone / name)
    (clone / name).mkdir()
    done = fetch(clone, "HEAD^1")
    assert done.returncode == 0 and "::" not in done.stdout and (clone / name / "rules.py").is_file()


def test_a_game_that_is_gone_does_not_stop_a_link_to_another(linked, tmp_path):
    theirs, clone = linked
    other = tmp_path / "other"
    shutil.copytree(theirs, other)
    theirs.rename(theirs.with_name("gone"))
    git(clone, "submodule", "add", other.as_uri(), LINK.replace("linked", "other"))
    git(clone, "commit", "-m", "another link")
    done = fetch(clone, "HEAD^1")
    assert done.returncode == 0 and done.stdout.count("::warning::") == 1
    # A new address is a change to the link too, although the commit stays the same.
    git(clone, "config", "--file", ".gitmodules", f"submodule.{LINK}.url", (tmp_path / "nowhere").as_uri())
    git(clone, "commit", "-am", "it moved")
    git(clone, "submodule", "sync")
    assert fetch(clone, "HEAD^1").returncode == 1


def test_without_links_there_is_nothing_to_do(tmp_path):
    git(tmp_path, "init")
    assert fetch(tmp_path).returncode == 0


@pytest.mark.parametrize("slow", [True, False])
def test_a_crawling_mirror_is_left_for_another(tmp_path, slow):
    tools, log, mirrors = tmp_path / "bin", tmp_path / "log", tmp_path / "mirrors.txt"
    tools.mkdir()
    mirrors.write_text("http://slow.example/\n", "utf-8")
    stand_ins = {
        "sudo": 'exec "$@"',
        "timeout": f'echo "timeout $1" >>"{log}"; shift; "$@"',
        "apt-get": f'echo "$*" >>"{log}"; case "$*" in *--download-only*) ! grep -q slow "{mirrors}" ;; esac',
    }
    if not slow:
        mirrors.write_text("http://fast.example/\n", "utf-8")
    for name, text in stand_ins.items():
        (tools / name).write_text(f"#!/bin/sh\n{text}\n", "utf-8")
        (tools / name).chmod(0o755)
    environment = os.environ | {"PATH": f"{tools}:{os.environ['PATH']}", "MIRRORS": str(mirrors)}
    script = REPO / ".github" / "install_emscripten.sh"
    done = subprocess.run(["sh", str(script), "7"], capture_output=True, text=True, env=environment)
    assert done.returncode == 0, done.stderr
    calls = log.read_text("utf-8").splitlines()
    assert [c for c in calls if c.startswith("timeout")] == (["timeout 7"] * 2 + ["timeout 21"] * 2 * slow)
    assert calls[-1] == "install --yes --no-install-recommends emscripten"
    assert ("archive.ubuntu.com" in mirrors.read_text("utf-8")) is slow
