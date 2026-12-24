"""What can go wrong with containers, in words that say what to do about it."""

from __future__ import annotations

from playtester.errors import PlaytesterError


class ContainerError(PlaytesterError):
    """The container could not be made or used. The game itself is not to blame."""


class ProgramNotStartedError(ContainerError):
    """The game's program could not be started at all, such as a file that is not there."""
