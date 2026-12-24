"""Failures that a person can do something about. The command line shows them without a traceback."""

from __future__ import annotations


class PlaytesterError(Exception):
    """Say what is wrong in `message`, and in `fix` the exact command or change that helps."""

    def __init__(self, message: str, fix: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.fix = fix
