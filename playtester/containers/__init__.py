"""Runs games, agents' shells and graders in containers, and carries their connections without a network.

from playtester.containers import open_box
with open_box(["./Game.x86_64"], folder="build", address="127.0.0.1:41873") as box: ...
"""

from playtester.containers.box import Box, Isolation, Limits, open_box
from playtester.containers.engine import Engine, find_engine
from playtester.containers.errors import ContainerError, ProgramNotStartedError
from playtester.containers.images import ensure_image, remove_images
from playtester.containers.start import box_for, build_for
from playtester.containers.workspace import Workspace, grade, open_workspace

__all__ = [
    "Box",
    "ContainerError",
    "Engine",
    "Isolation",
    "Limits",
    "ProgramNotStartedError",
    "Workspace",
    "box_for",
    "build_for",
    "ensure_image",
    "find_engine",
    "grade",
    "open_box",
    "open_workspace",
    "remove_images",
]
