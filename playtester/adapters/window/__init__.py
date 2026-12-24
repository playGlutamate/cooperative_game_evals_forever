"""For games in Python with a window that is not Pygame's: turtle, tkinter, Arcade and others.

They need no change, and nothing goes into them: the screen driver plays them by picture, keys and mouse.
"""

from __future__ import annotations

import re
from pathlib import Path

from playtester.adapters.python.program import main_file, settings_for

NAMES = "turtle|tkinter|arcade|pyglet|pyray|raylib|ursina|kivy|panda3d|direct|wx|PyQt[56]|PySide[26]"
USES = re.compile(rf"^\s*(import|from)\s+({NAMES})\b", re.MULTILINE)
LOOP = re.compile(r"__main__|\.?(mainloop|run|exec_?)\(\)")
SCREEN = """\
# The agent sees pictures of the game's window, and has keys and a mouse.
way = "screen"
"""


def settings(root: Path) -> str:
    return settings_for("window", root, main_file(root, USES, LOOP)) + SCREEN
