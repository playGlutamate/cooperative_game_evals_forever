"""Starting programs, and what an error says when one fails."""

import shutil
import sys

import pytest

from playtester.game import GameNotStarted
from playtester.programs import startable


def test_windows_finds_npm_by_its_whole_name(monkeypatch: pytest.MonkeyPatch) -> None:
    known = {"npm": r"C:\node\npm.CMD"}
    monkeypatch.setattr(shutil, "which", lambda name, path=None: known.get(name))
    monkeypatch.setattr(sys, "platform", "win32")
    assert startable(["npm", "run", "dev"]) == [known["npm"], "run", "dev"]
    assert startable(["nothing"]) == ["nothing"]
    monkeypatch.setattr(sys, "platform", "linux")
    assert startable(["npm", "run", "dev"]) == ["npm", "run", "dev"]


def test_an_error_shows_what_the_program_said_last() -> None:
    assert str(GameNotStarted("It ended.", "Look.", log="first\nno such port\n")).endswith("no such port")
    assert str(GameNotStarted("It ended.")) == "It ended."
